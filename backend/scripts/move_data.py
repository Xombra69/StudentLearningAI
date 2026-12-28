"""Rehearse moving the Streamlit app's data to the PostgreSQL test database.

The original is only read. Everything is read back as each student, through the security
rules, and compared with the original. The Streamlit app's own code works out the old
numbers and the API's code the new ones. If anything differs, nothing is saved.
Use --replace to throw away the previous rehearsal and move the data again.

The uploaded files are copied to the API's file storage: see app/storage.py."""
import json
import sqlite3
import sys
import tempfile
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

import numpy as np  # noqa: E402
import psycopg  # noqa: E402

from app import storage  # noqa: E402
from app.agents import performance_agent  # noqa: E402
from app.database import db, postgres  # noqa: E402
from app.services import progress  # noqa: E402
from app.utils import clock  # noqa: E402

SOURCE = BACKEND.parent / "data"
REHEARSAL = "Data rehearsal"
PAGES = "everything on Today and Progress"
# Tables whose contents are compared. The other old tables can be recalculated.
TABLES = {"students": "id", "subjects": "student_id", "tasks": "student_id",
          "study_schedules": "student_id", "saved_notes": "student_id",
          "interactions": "student_id", "asked_questions": "student_id",
          "quiz_results": "student_id", "incorrect_answers": None}


# ---- Reading the original ----

class OldApp:
    """The Streamlit app's own code, reading a temporary copy of its database."""

    def __init__(self, path):
        root = str(BACKEND.parent)
        if root not in sys.path:
            sys.path.append(root)       # last, so that nothing of the API is replaced
        from agents import performance_agent as old_performance
        from database import db as old_db
        from services import progress as old_progress
        self.db, self.progress, self.performance_agent = old_db, old_progress, old_performance
        self.path = path

    def __enter__(self):
        self.before, self.db.DB_PATH = self.db.DB_PATH, self.path
        return self

    def __exit__(self, *error):
        self.db.DB_PATH = self.before


def copy_original(source, folder):
    """A temporary copy, brought up to the newest table layout."""
    path = folder / "old.db"
    original = sqlite3.connect(f"{(source / 'student_learning.db').resolve().as_uri()}?mode=ro",
                               uri=True)
    copy = sqlite3.connect(path)
    try:
        original.backup(copy)
    finally:
        copy.close()
        original.close()
    with OldApp(path) as old:
        old.db.init_db()
    return path


def rows(path, table):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    try:
        return [dict(r) for r in conn.execute(f"SELECT * FROM {table} ORDER BY id")]
    finally:
        conn.close()


def read_library(source):
    """Every file, with its passages and vectors from the search index."""
    files = []
    root = source / "libraries"
    for path in sorted(root.glob("*/*/*")) if root.exists() else []:
        student_id, subject_id = int(path.parts[-3]), int(path.parts[-2])
        files.append({"student_id": student_id, "subject_id": subject_id, "name": path.name,
                      "size": path.stat().st_size, "path": path, "chunks": []})
    found = {(f["student_id"], f["subject_id"], f["name"]): f for f in files}
    for index in sorted((source / "indexes").glob("*.npz")):
        with np.load(index) as data:
            vectors, chunks = data["vectors"], json.loads(str(data["chunks"]))
        for chunk, vector in zip(chunks, vectors, strict=True):
            key = (int(index.stem), chunk["subject_id"], chunk["source"])
            if key not in found:
                sys.exit("The search index mentions a file that is not in the library. "
                         "Open the Streamlit library page once, then try again.")
            found[key]["chunks"].append((chunk["page"], chunk["text"], vector))
    return files


# ---- Writing to PostgreSQL ----

def utc(text):
    return datetime.fromisoformat(text).replace(tzinfo=timezone.utc)


def india(text):
    return datetime.fromisoformat(text).replace(tzinfo=clock.INDIA) if text else None


def add(conn, table, records):
    """Insert the records in order and return their new IDs."""
    if not records:
        return []
    columns = list(records[0])
    ids = []
    with conn.cursor() as cur:
        cur.executemany(
            f"INSERT INTO app.{table} ({', '.join(columns)}) "
            f"VALUES ({', '.join(['%s'] * len(columns))}) RETURNING *",
            [list(r.values()) for r in records], returning=True)
        while True:
            ids.append(cur.fetchone().get("id"))
            if not cur.nextset():
                return ids


def move(conn, old, files, name=REHEARSAL):
    """Copy everything into a new institution. Returns old ID -> new ID for each table."""
    institution = add(conn, "institutions", [{"name": name}])[0]
    ids = {"institution": institution}

    def move_table(source, target, convert):
        records = rows(old, source)
        new = add(conn, target, [{"institution_id": institution, **convert(r)} for r in records])
        ids[source] = dict(zip([r["id"] for r in records], new, strict=True))

    def subject(record):
        return record["subject_id"] and ids["subjects"][record["subject_id"]]

    def student(record):
        return ids["students"][record["student_id"]]

    # Real addresses are chosen when accounts are made in step 6
    move_table("students", "users", lambda r: {
        "email": f"profile-{r['id']}@institution-{institution}.invalid", "name": r["name"],
        "role": "student", "created_at": utc(r["created_at"])})
    add(conn, "student_profiles", [{
        "user_id": ids["students"][r["id"]], "institution_id": institution,
        "programme": r["course"], "avatar": r["avatar"], "daily_limit": r["daily_limit"],
        "created_at": utc(r["created_at"])} for r in rows(old, "students")])
    move_table("subjects", "study_subjects", lambda r: {
        "student_id": student(r), "name": r["name"], "exam_date": r["exam_date"]})
    move_table("tasks", "tasks", lambda r: {
        "student_id": student(r), "subject_id": subject(r), "title": r["title"],
        "deadline": r["deadline"], "start_date": r["start_date"], "minutes": r["minutes"],
        "status": r["status"], "source": r["source"], "topics": r["topics"]})
    move_table("study_schedules", "study_sessions", lambda r: {
        "student_id": student(r), "task_id": ids["tasks"][r["task_id"]],
        "starts_at": india(r["start_time"]), "minutes": r["minutes"], "topic": r["topic"],
        "status": r["status"], "completed_at": india(r["completed_at"])})
    move_table("saved_notes", "notes", lambda r: {
        "student_id": student(r), "title": r["title"], "content": r["content"],
        "created_at": utc(r["created_at"])})
    move_table("interactions", "chat_messages", lambda r: {
        "student_id": student(r), "role": r["role"], "message": r["message"],
        "created_at": utc(r["created_at"])})
    move_table("asked_questions", "asked_questions", lambda r: {
        "student_id": student(r), "topic": r["topic"], "question": r["question"],
        "created_at": utc(r["asked_at"])})

    # The first app kept a quiz's score and wrong answers, but not its questions
    quiz_ids = {r["id"]: str(uuid.uuid4()) for r in rows(old, "quiz_results")}
    add(conn, "quizzes", [{
        "id": quiz_ids[r["id"]], "institution_id": institution, "kind": "practice",
        "owner_id": student(r), "subject_id": subject(r), "topic": r["topic"],
        "asked": r["total"], "status": "open", "created_at": utc(r["taken_at"])}
        for r in rows(old, "quiz_results")])
    move_table("quiz_results", "quiz_attempts", lambda r: {
        "quiz_id": quiz_ids[r["id"]], "student_id": student(r), "score": r["score"],
        "total": r["total"], "submitted_at": utc(r["taken_at"])})
    owner = {r["id"]: student(r) for r in rows(old, "quiz_results")}
    position = {}

    def answer(r):
        position[r["quiz_id"]] = position.get(r["quiz_id"], 0) + 1
        return {"attempt_id": ids["quiz_results"][r["quiz_id"]],
                "student_id": owner[r["quiz_id"]], "position": position[r["quiz_id"]],
                "question": r["question"], "given_answer": r["given_answer"],
                "correct_answer": r["correct_answer"], "is_correct": False}

    move_table("incorrect_answers", "attempt_answers", answer)

    for f in files:
        f["storage_path"] = storage.new_path(student(f))
    documents = add(conn, "documents", [{
        "institution_id": institution, "student_id": student(f), "subject_id": subject(f),
        "name": f["name"], "kind": Path(f["name"]).suffix[1:].lower(), "size": f["size"],
        "storage_path": f["storage_path"]} for f in files])
    add(conn, "document_chunks", [{
        "institution_id": institution, "student_id": student(f), "document_id": document,
        "page": page, "position": number, "content": text, "embedding": db.vector_text(vector)}
        for f, document in zip(files, documents, strict=True)
        for number, (page, text, vector) in enumerate(f["chunks"], start=1)])
    return ids


# ---- Reading back as each student ----

READ_BACK = {
    "students": """SELECT u.id, u.name, p.programme AS course, u.created_at, p.avatar, p.daily_limit
                   FROM app.users u JOIN app.student_profiles p ON p.user_id = u.id""",
    "subjects": "SELECT id, student_id, name, exam_date FROM app.study_subjects",
    "tasks": """SELECT id, student_id, title, deadline, minutes, status, topics, subject_id,
                       source, start_date FROM app.tasks""",
    "study_schedules": """SELECT id, student_id, task_id, starts_at AS start_time, minutes, status,
                                 topic, completed_at FROM app.study_sessions""",
    "saved_notes": "SELECT id, student_id, title, content, created_at FROM app.notes",
    "interactions": "SELECT id, student_id, role, message, created_at FROM app.chat_messages",
    "asked_questions": """SELECT id, student_id, topic, question, created_at AS asked_at
                          FROM app.asked_questions""",
    "quiz_results": """SELECT a.id, a.student_id, q.topic, a.score, a.total,
                              a.submitted_at AS taken_at, q.subject_id
                       FROM app.quiz_attempts a JOIN app.quizzes q ON q.id = a.quiz_id""",
    "incorrect_answers": """SELECT id, attempt_id AS quiz_id, question, given_answer,
                                   correct_answer FROM app.attempt_answers WHERE NOT is_correct""",
}
POINTS_TO = {"student_id": "students", "subject_id": "subjects", "task_id": "tasks",
             "quiz_id": "quiz_results"}


@contextmanager
def as_student(conn, user_id):
    """Use the API's restricted role, so the security rules apply."""
    with conn.transaction():
        conn.execute("SELECT set_config('app.user_id', %s, true), "
                     "set_config('role', 'app_backend', true)", (str(user_id),))
        yield
        conn.execute("RESET ROLE")


def read_back(conn, ids):
    """What the students can see in PostgreSQL, with the IDs and formats of the first app."""
    old_ids = {t: {new: old for old, new in ids[t].items()} for t in TABLES}
    found = {table: [] for table in TABLES}
    for user_id in ids["students"].values():
        with as_student(conn, user_id):
            for table, query in READ_BACK.items():
                for row in conn.execute(query):
                    row = db.plain(row)
                    row["id"] = old_ids[table][row["id"]]
                    for column, target in POINTS_TO.items():
                        if row.get(column) is not None:
                            row[column] = old_ids[target][row[column]]
                    found[table].append(row)
    return {table: sorted(rows, key=lambda r: r["id"]) for table, rows in found.items()}


def with_new_ids(value, ids, table=None):
    """The first app's results with the new IDs, so both can be compared."""
    if isinstance(value, list):
        return [with_new_ids(v, ids, table) for v in value]
    if not isinstance(value, dict):
        return value
    result = {}
    for key, item in value.items():
        target = table if key == "id" else POINTS_TO.get(key)
        if target and item is not None:
            result[key] = ids[target][item]
        else:
            inner = {"tasks": "tasks", "sessions": "study_schedules"}.get(key, table)
            result[key] = with_new_ids(item, ids, inner)
    return result


def figures(app, student_ids, now, ids=None):
    """The numbers an app shows, worked out by its own code. app is OldApp or this module."""
    result = {}
    for number, sid in enumerate(student_ids, start=1):
        who = f"Profile {number}: "
        today, overview = app.progress.today_stats(sid, now), app.progress.overview(sid)
        plan = app.progress.study_plan(sid, now=now)
        subjects = [s["id"] for s in app.db.list_subjects(sid)]
        mastery = [app.performance_agent.mastery(sid, s) for s in subjects]
        summary = [app.performance_agent.subject_summary(sid, s) for s in subjects]
        result[who + "quizzes"] = today["quizzes"]
        result[who + "average score %"] = today["average"]
        result[who + "topic scores %"] = ", ".join(
            str(t["percent"]) for t in overview["analysis"]["topics"])
        result[who + "questions asked"] = overview["analysis"]["questions_asked"]
        result[who + "sessions done"] = f"{plan['sessions_done']} of {plan['sessions']}"
        result[who + "topics mastered"] = sum(t["status"] == "Mastered" for m in mastery for t in m)
        everything = [today, overview, plan, mastery, summary]
        result[who + PAGES] = with_new_ids(everything, ids) if ids else everything
    return result


def compare_library(conn, ids, files):
    """Checks file names, passages, vectors and search order."""
    old = {}
    for f in files:
        old.setdefault(f["student_id"], []).append(f)
    same_text = same_vectors = same_search = True
    count = {"documents": 0, "passages": 0}
    for student_id, user_id in ids["students"].items():
        mine = sorted(old.get(student_id, []), key=lambda f: (f["subject_id"], f["name"]))
        expected = [(ids["subjects"][f["subject_id"]], f["name"], f["size"], n, page, text)
                    for f in mine for n, (page, text, _) in enumerate(f["chunks"], start=1)]
        vectors = [v for f in mine for _, _, v in f["chunks"]]
        with as_student(conn, user_id):
            count["documents"] += conn.execute(
                "SELECT count(*) AS n FROM app.documents").fetchone()["n"]
            found = conn.execute(
                "SELECT d.subject_id, d.name, d.size, c.position, c.page, c.content, "
                "c.embedding::text AS v, c.id FROM app.document_chunks c "
                "JOIN app.documents d ON d.id = c.document_id").fetchall()
            found.sort(key=lambda r: (r["subject_id"], r["name"], r["position"]))
            expected_order = sorted(range(len(expected)), key=lambda i: expected[i][:2] + expected[i][3:4])
            expected = [expected[i] for i in expected_order]
            vectors = [vectors[i] for i in expected_order]
            count["passages"] += len(found)
            same_text &= [tuple(r.values())[:6] for r in found] == expected
            back = [np.array(json.loads(r["v"]), dtype=np.float32) for r in found]
            same_vectors &= len(back) == len(vectors) and all(
                np.array_equal(a, b.astype(np.float32)) for a, b in zip(back, vectors))
            if vectors and same_vectors:
                matrix = np.array(vectors, dtype=np.float64)
                matrix /= np.linalg.norm(matrix, axis=1, keepdims=True)
                # Ask with a few of the passages themselves, spread over the library
                for i in range(0, len(vectors), max(1, len(vectors) // 5)):
                    scores = matrix @ matrix[i]
                    best = conn.execute(
                        "SELECT id FROM app.document_chunks ORDER BY embedding "
                        "OPERATOR(extensions.<=>) %s::extensions.vector LIMIT 5",
                        (db.vector_text(vectors[i]),)).fetchall()
                    place = {r["id"]: n for n, r in enumerate(found)}
                    theirs = [scores[place[r["id"]]] for r in best]
                    same_search &= np.allclose(theirs, np.sort(scores)[::-1][:5], atol=1e-5)
    passages = sum(len(f["chunks"]) for f in files)
    return [("Documents", len(files), count["documents"]),
            ("Text passages", passages, count["passages"]),
            ("Passage text identical", True, same_text),
            ("Search vectors identical", True, same_vectors),
            ("Search finds the same passages", True, bool(same_search))]


def compare(conn, old, files, ids):
    """A list of (what, old, new)."""
    new = read_back(conn, ids)
    report = []
    for table in TABLES:
        before = rows(old, table)
        for row in before:
            row["topics"] = row.get("topics") and json.dumps(json.loads(row["topics"]))
        after = [{"topics": None, **row} for row in new[table]]
        report.append((f"{table} (rows)", len(before), len(after)))
        report.append((f"{table} (every value)", True, before == after))
    now = clock.now()
    with OldApp(old) as app:
        before = figures(app, ids["students"], now, ids)
    after = {}
    for number, user_id in enumerate(ids["students"].values(), start=1):
        with as_student(conn, user_id), db.borrow(conn):
            mine = figures(sys.modules[__name__], [user_id], now)
        after.update({k.replace("Profile 1", f"Profile {number}"): v for k, v in mine.items()})
    for label in before:
        if label.endswith(PAGES):
            report.append((label, True, before[label] == after[label]))
        else:
            report.append((label, before[label], after[label]))
    return report + compare_library(conn, ids, files)


def remove_rehearsal(conn, name=REHEARSAL):
    """Delete an earlier rehearsal, and only that. Returns the paths of its stored files."""
    paths = []
    if conn.execute("SELECT 1 FROM app.users u JOIN app.institutions i ON i.id = u.institution_id "
                    "WHERE i.name = %s AND u.firebase_uid IS NOT NULL", (name,)).fetchone():
        sys.exit("The test copy now has accounts that people sign in with, so it was kept.")
    found = conn.execute("SELECT id FROM app.institutions WHERE name = %s", (name,)).fetchall()
    for row in found:
        paths += [d["storage_path"] for d in conn.execute(
            "SELECT storage_path FROM app.documents WHERE institution_id = %s", (row["id"],))]
        for table in ("agent_runs", "jobs", "note_highlights", "quiz_answer_keys", "quiz_questions",
                      "document_chunks", "documents", "attempt_answers", "quiz_attempts", "quizzes",
                      "asked_questions", "chat_messages", "notes", "study_sessions", "tasks",
                      "study_subjects", "student_profiles", "users", "audit_logs"):
            conn.execute(f"DELETE FROM app.{table} WHERE institution_id = %s", (row["id"],))
        conn.execute("DELETE FROM app.institutions WHERE id = %s", (row["id"],))
    return paths


def show(report):
    width = max(len(r[0]) for r in report)
    print(f"{'':<{width}}  {'Old':>14}  {'New':>14}")
    words = {True: "yes", False: "NO"}
    for what, before, after in report:
        if before is True:
            before, after = "", words[after]
        flag = "" if after == "yes" or before == after else "  <-- different"
        print(f"{what:<{width}}  {before!s:>14}  {after!s:>14}{flag}")


def main(source=SOURCE, replace=False):
    if not (source / "student_learning.db").exists():
        sys.exit(f"Nothing to move: there is no database in {source}")
    files = read_library(source)
    # Windows may still hold the copy open for a moment, so ignore clean-up errors
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        old = copy_original(source, Path(folder))
        with postgres.connect("DATABASE_URL") as conn:
            exists = conn.execute("SELECT 1 FROM app.institutions WHERE name = %s",
                                  (REHEARSAL,)).fetchone()
            if exists and not replace:
                conn.rollback()
                sys.exit("There is already a rehearsal. Add --replace to move the data again.")
            old_paths = remove_rehearsal(conn)
            ids = move(conn, old, files)
            report = compare(conn, old, files, ids)
            show(report)
            if any(before != after for _, before, after in report):
                conn.rollback()
                sys.exit("\nSomething differs, so nothing was saved.")
            try:
                for f in files:
                    storage.save(f["storage_path"], f["path"].read_bytes())
                conn.commit()
            except BaseException:
                for f in files:
                    storage.discard(f["storage_path"])
                raise
    for path in old_paths:
        storage.discard(path)
    print("\nEverything matches. The copy is saved in the test database.")
    for number, new_id in enumerate(ids["students"].values(), start=1):
        print(f"To act as profile {number} in the API, use student ID {new_id}.")


if __name__ == "__main__":
    try:
        main(replace="--replace" in sys.argv[1:])
    except psycopg.Error as error:
        sys.exit(f"The database refused this, so nothing was saved: {error}")
