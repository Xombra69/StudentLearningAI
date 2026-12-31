"""Everything the API reads and writes in PostgreSQL.

Every call names the student it is for. The database looks that person up and applies its
own security rules, so a mistake here still cannot reach another student's records.

Dates and times are returned as text, the way the study rules expect them: planned and
finished times in India time, and the time a record was created in UTC."""
import json
import threading
import uuid
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import date, datetime, timezone

import psycopg
from psycopg.pq import TransactionStatus
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from app.database import postgres
from app.utils import clock

POOL_SIZE = 5
UTC_TIMES = {"created_at", "taken_at", "asked_at"}

_open = ContextVar("open_connection", default=None)     # set inside transaction()
_pool = None
_pool_lock = threading.Lock()


# ---- Connections ----

class Shared:
    """The connection of a transaction, and the student it is acting for."""

    def __init__(self, conn):
        self.conn, self.student_id = conn, None

    def act_as(self, student_id):
        if student_id is not None and student_id != self.student_id:
            self.conn.execute("SELECT set_config('app.user_id', %s, true)", (str(int(student_id)),))
            self.student_id = student_id


def _get_pool():
    global _pool
    with _pool_lock:
        if _pool is None:
            url = postgres.address("APP_DATABASE_URL")
            _pool = ConnectionPool(
                url, min_size=1, max_size=POOL_SIZE, timeout=15, open=True,
                kwargs={"sslmode": postgres.ssl_mode(url), "connect_timeout": 15,
                        "prepare_threshold": None, "row_factory": dict_row, "autocommit": True})
        return _pool


def close():
    global _pool
    with _pool_lock:
        if _pool is not None:
            _pool.close()
        _pool = None


def _begin(pool, student_id):
    """Take a connection and start a transaction for this student."""
    start = "BEGIN"
    if student_id is not None:
        start += f"; SET LOCAL app.user_id = '{int(student_id)}'"       # one trip, not two
    for attempt in range(POOL_SIZE + 1):
        conn = pool.getconn()
        try:
            conn.execute(start)
            return conn
        except psycopg.OperationalError:        # it was closed while it was not in use
            pool.putconn(conn)
            if attempt == POOL_SIZE:
                raise
        except BaseException:
            pool.putconn(conn)
            raise


@contextmanager
def get_connection(student_id=None):
    """A transaction acting for one student: saved if the block succeeds, else undone.

    Inside transaction() the shared connection is used, which saves at the end."""
    shared = _open.get()
    if shared is not None:
        shared.act_as(student_id)
        yield shared.conn
        return
    pool = _get_pool()
    conn = _begin(pool, student_id)
    try:
        yield conn
        if conn.info.transaction_status == TransactionStatus.INERROR:
            raise RuntimeError("A failed database call was ignored")
        conn.execute("COMMIT")
    except BaseException:
        if not conn.closed:
            conn.execute("ROLLBACK")
        raise
    finally:
        pool.putconn(conn)


@contextmanager
def transaction():
    """Make every database call inside the block succeed together or not at all.

    Pages that read a lot use it too, because sharing a transaction saves two of the
    three trips to the database that each call needs on its own."""
    if _open.get() is not None:
        yield
        return
    with get_connection() as conn, borrow(conn):
        yield


@contextmanager
def borrow(conn):
    """Make the functions here use this connection. Whoever opened it saves or undoes."""
    token = _open.set(Shared(conn))
    try:
        yield
    finally:
        _open.reset(token)


def check():
    """Raise an error if the database cannot be reached."""
    with get_connection() as conn:
        conn.execute("SELECT 1")


# ---- Helpers ----

def plain(row):
    """Dates, times and lists as text."""
    if row is None:
        return None
    result = {}
    for column, value in row.items():
        if isinstance(value, datetime):
            if column in UTC_TIMES:
                value = value.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
            else:
                value = india(value).isoformat(timespec="minutes")
        elif column == "topics" and value is not None:
            value = json.dumps(value)
        elif hasattr(value, "isoformat"):
            value = value.isoformat()
        result[column] = value
    return result


def india(moment):
    """A database time as India time, without a zone."""
    return moment.astimezone(clock.INDIA).replace(tzinfo=None)


def from_india(text):
    """The opposite: text in India time as an exact moment."""
    return datetime.fromisoformat(text).replace(tzinfo=clock.INDIA)


def as_uuid(text):
    """The ID of a job or quiz, or None if the text is not one."""
    try:
        return uuid.UUID(text)
    except ValueError:
        return None


def _all(student_id, sql, params=()):
    with get_connection(student_id) as conn:
        return [plain(row) for row in conn.execute(sql, params)]


def _one(student_id, sql, params=()):
    with get_connection(student_id) as conn:
        return plain(conn.execute(sql, params).fetchone())


def _change(student_id, sql, params=()):
    """Run a change and return how many records it touched."""
    with get_connection(student_id) as conn:
        return conn.execute(sql, params).rowcount


def _add(student_id, table, /, **values):
    """Add one of the student's records and return its ID. Names come from this file only."""
    columns = ", ".join(values)
    marks = ", ".join(["%s"] * len(values))
    with get_connection(student_id) as conn:
        return conn.execute(
            f"INSERT INTO app.{table} (institution_id, {columns}) "
            f"VALUES (app.my_institution(), {marks}) RETURNING id",
            list(values.values())).fetchone()["id"]


# ---- Profile ----

def get_student(student_id):
    return _one(student_id,
                "SELECT u.id, u.name, p.programme AS course, u.created_at, p.avatar, p.daily_limit, "
                "p.notice_seen_at IS NOT NULL AS notice_seen, "
                "(SELECT f.id::text FROM app.profile_photos f WHERE f.student_id = u.id) AS photo "
                "FROM app.users u JOIN app.student_profiles p ON p.user_id = u.id "
                "WHERE u.id = %s", (student_id,))


def get_student_record(student_id):
    return _one(student_id, "SELECT roll_number, year FROM app.student_profiles WHERE user_id = %s",
                (student_id,))


def get_active_days(student_id):
    """The days, in India time, on which the student finished a quiz or handed in files."""
    rows = _all(student_id, """
        SELECT DISTINCT (moment AT TIME ZONE interval '5 hours 30 minutes')::date AS day
        FROM (SELECT submitted_at AS moment FROM app.quiz_attempts WHERE student_id = %(id)s
              UNION ALL SELECT app.handed_in_at(id) FROM app.quizzes WHERE kind = 'class'
              UNION ALL SELECT created_at FROM app.submission_files WHERE student_id = %(id)s) m
        WHERE moment IS NOT NULL""", {"id": student_id})
    return [date.fromisoformat(row["day"]) for row in rows]


def get_attendance_days(student_id):
    """For each day, how many of the classes with attendance the student attended."""
    return _all(student_id, "SELECT day, count(*) FILTER (WHERE present) AS attended, count(*) AS held "
                            "FROM app.attendance WHERE student_id = %s GROUP BY day ORDER BY day",
                (student_id,))


def set_avatar(student_id, avatar):
    _change(student_id, "UPDATE app.student_profiles SET avatar = %s WHERE user_id = %s",
            (avatar, student_id))


def set_notice_seen(student_id):
    _change(student_id, "UPDATE app.student_profiles SET notice_seen_at = now() "
                        "WHERE user_id = %s AND notice_seen_at IS NULL", (student_id,))


def set_daily_limit(student_id, minutes):
    _change(student_id, "UPDATE app.student_profiles SET daily_limit = %s WHERE user_id = %s",
            (minutes, student_id))


# ---- Subjects ----

SUBJECT = ("SELECT id, student_id, name, exam_date, course_id, (SELECT c.code FROM app.courses c "
           "WHERE c.id = course_id) AS course, enrolled_course_id IS NOT NULL AS enrolled FROM app.study_subjects WHERE student_id = %s")


def add_subject(student_id, name):
    return _add(student_id, "study_subjects", student_id=student_id, name=name)


def list_subjects(student_id):
    return _all(student_id, SUBJECT + " ORDER BY lower(name)", (student_id,))


def get_subject(student_id, subject_id):
    return _one(student_id, SUBJECT + " AND id = %s", (student_id, subject_id))


def rename_subject(student_id, subject_id, name):
    return _change(student_id, "UPDATE app.study_subjects SET name = %s "
                   "WHERE id = %s AND student_id = %s", (name, subject_id, student_id)) > 0


def set_exam_date(student_id, subject_id, exam_date):
    """exam_date is 'YYYY-MM-DD', or None to clear it."""
    return _change(student_id, "UPDATE app.study_subjects SET exam_date = %s "
                   "WHERE id = %s AND student_id = %s", (exam_date, subject_id, student_id)) > 0


def set_course(student_id, subject_id, course_id):
    """Share the subject's practice results with a course, or with nobody if it is None."""
    return _change(student_id, "UPDATE app.study_subjects SET course_id = %s "
                   "WHERE id = %s AND student_id = %s", (course_id, subject_id, student_id)) > 0


def delete_subject(student_id, subject_id):
    """Remove a subject and its documents. The database itself keeps the tasks and quiz
    history, without a subject."""
    return _change(student_id, "DELETE FROM app.study_subjects WHERE id = %s AND student_id = %s",
                   (subject_id, student_id)) > 0


# ---- Documents ----

DOCUMENT = ("SELECT id, subject_id, name, kind, size, storage_path FROM app.documents "
            "WHERE student_id = %s")


def list_documents(student_id, subject_id=None):
    if subject_id is None:
        return _all(student_id, DOCUMENT + " ORDER BY subject_id, lower(name), id", (student_id,))
    return _all(student_id, DOCUMENT + " AND subject_id = %s ORDER BY lower(name), id",
                (student_id, subject_id))


def add_document(student_id, subject_id, name, kind, size, storage_path, chunks):
    """chunks is a list of (page, text, vector)."""
    with transaction():
        document_id = _add(student_id, "documents", student_id=student_id, subject_id=subject_id,
                           name=name, kind=kind, size=size, storage_path=storage_path)
        with get_connection(student_id) as conn, conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO app.document_chunks (institution_id, student_id, document_id, page, "
                "position, content, embedding) VALUES (app.my_institution(), %s, %s, %s, %s, %s, %s)",
                [(student_id, document_id, page, position, text, vector_text(vector))
                 for position, (page, text, vector) in enumerate(chunks, start=1)])
    return document_id


def move_document(student_id, document_id, subject_id):
    return _change(student_id, "UPDATE app.documents SET subject_id = %s "
                   "WHERE id = %s AND student_id = %s", (subject_id, document_id, student_id)) > 0


def delete_document(student_id, document_id):
    return _change(student_id, "DELETE FROM app.documents WHERE id = %s AND student_id = %s",
                   (document_id, student_id)) > 0


def vector_text(vector):
    return "[" + ",".join(repr(float(x)) for x in vector) + "]"


def search_chunks(student_id, vector, limit, subject_id=None):
    """The passages closest to a vector, best first."""
    where, params = "c.student_id = %s", [student_id]
    if subject_id is not None:
        where += " AND d.subject_id = %s"
        params.append(subject_id)
    distance = "c.embedding OPERATOR(extensions.<=>) %s::extensions.vector"
    return _all(student_id,
                f"SELECT d.name AS source, d.subject_id, c.page, c.content AS text, "
                f"1 - ({distance}) AS score FROM app.document_chunks c "
                f"JOIN app.documents d ON d.id = c.document_id WHERE {where} "
                f"ORDER BY {distance}, c.id LIMIT %s",
                [vector_text(vector), *params, vector_text(vector), limit])


# ---- Tasks and study sessions ----

TASK = ("t.id, t.student_id, t.title, t.deadline, t.minutes, t.status, t.topics, t.subject_id, "
        "t.source, t.start_date")
DONE = ("COALESCE((SELECT SUM(s.minutes) FROM app.study_sessions s "
        "WHERE s.task_id = t.id AND s.status = 'done'), 0)")


def add_task(student_id, title, deadline, minutes, subject_id=None,
             source=None, topics=None, start_date=None):
    """source is 'plan' or 'revision' for tasks made by Plan this subject."""
    return _add(student_id, "tasks", student_id=student_id, title=title, deadline=deadline,
                minutes=minutes, subject_id=subject_id, source=source, topics=topics,
                start_date=start_date)


def get_tasks(student_id):
    return _all(student_id, f"SELECT {TASK}, t.minutes - {DONE} AS remaining FROM app.tasks t "
                "WHERE t.student_id = %s AND t.status = 'pending' ORDER BY t.id", (student_id,))


def get_all_tasks(student_id):
    """Every task, finished or not, with the minutes already studied."""
    return _all(student_id, f"SELECT {TASK}, {DONE} AS done_minutes FROM app.tasks t "
                "WHERE t.student_id = %s ORDER BY t.deadline, t.id", (student_id,))


def set_task_topics(student_id, task_id, topics_json):
    return _change(student_id, "UPDATE app.tasks SET topics = %s WHERE id = %s AND student_id = %s",
                   (topics_json, task_id, student_id)) > 0


def delete_plan_tasks(student_id, subject_id):
    """Remove a subject's generated tasks that have no finished session yet."""
    return _change(student_id,
                   "DELETE FROM app.tasks t WHERE t.student_id = %s AND t.subject_id = %s "
                   "AND t.status = 'pending' AND t.source IN ('plan', 'revision') "
                   "AND NOT EXISTS (SELECT 1 FROM app.study_sessions s "
                   "WHERE s.task_id = t.id AND s.status = 'done')", (student_id, subject_id))


def complete_task(student_id, task_id):
    """Mark a task done and drop its remaining planned sessions."""
    with get_connection(student_id) as conn:
        found = conn.execute("UPDATE app.tasks SET status = 'done' WHERE id = %s AND student_id = %s",
                             (task_id, student_id)).rowcount
        if found:
            conn.execute("DELETE FROM app.study_sessions WHERE task_id = %s AND status = 'planned'",
                         (task_id,))
        return found > 0


def get_sessions(student_id):
    return _all(student_id,
                "SELECT s.id, s.student_id, s.task_id, s.starts_at AS start_time, s.minutes, "
                "s.status, s.topic, s.completed_at, t.title, t.subject_id "
                "FROM app.study_sessions s JOIN app.tasks t ON t.id = s.task_id "
                "WHERE s.student_id = %s ORDER BY s.starts_at, s.id", (student_id,))


def replace_planned_for(student_id, task_ids, sessions):
    """Replace the planned sessions of the given tasks only."""
    with get_connection(student_id) as conn, conn.cursor() as cur:
        cur.execute("DELETE FROM app.study_sessions WHERE student_id = %s "
                    "AND task_id = ANY(%s) AND status = 'planned'", (student_id, list(task_ids)))
        cur.executemany(
            "INSERT INTO app.study_sessions (institution_id, student_id, task_id, starts_at, "
            "minutes, topic) VALUES (app.my_institution(), %s, %s, %s, %s, %s)",
            [(student_id, s["task_id"], from_india(s["start_time"]), s["minutes"], s.get("topic"))
             for s in sessions])


def complete_session(student_id, session_id, now=None):
    """Mark a session done and remember when it was finished."""
    finished = (now or clock.now()).replace(second=0, microsecond=0, tzinfo=clock.INDIA)
    with get_connection(student_id) as conn:
        session = conn.execute("SELECT task_id FROM app.study_sessions "
                               "WHERE id = %s AND student_id = %s FOR UPDATE",
                               (session_id, student_id)).fetchone()
        if session is None:
            return False
        conn.execute("UPDATE app.study_sessions SET status = 'done', "
                     "completed_at = %s WHERE id = %s AND status <> 'done'", (finished, session_id))
        conn.execute(f"UPDATE app.tasks t SET status = 'done' WHERE t.id = %s AND t.minutes <= {DONE}",
                     (session["task_id"],))
        return True


# ---- Notes and chat ----

NOTE = ("SELECT id, student_id, subject_id, title, content, created_at FROM app.notes "
        "WHERE student_id = %s")


def save_note(student_id, title, content, subject_id=None):
    return _add(student_id, "notes", student_id=student_id, title=title, content=content,
                subject_id=subject_id)


def get_notes(student_id):
    return _all(student_id, NOTE + " ORDER BY id DESC", (student_id,))


def get_note(student_id, note_id):
    """One note with its highlights, or None."""
    with get_connection(student_id) as conn:
        note = plain(conn.execute(NOTE + " AND id = %s", (student_id, note_id)).fetchone())
        if note:
            note["highlights"] = conn.execute(
                'SELECT start_at AS start, end_at AS "end", style FROM app.note_highlights '
                "WHERE note_id = %s ORDER BY id", (note_id,)).fetchall()
        return note


def set_highlights(student_id, note_id, highlights):
    """Replace a note's highlights: a list of start, end and style."""
    with get_connection(student_id) as conn, conn.cursor() as cur:
        # Locked, so that two saves at once cannot mix their highlights
        if not cur.execute("SELECT 1 FROM app.notes WHERE id = %s AND student_id = %s FOR UPDATE",
                           (note_id, student_id)).fetchone():
            return False
        cur.execute("DELETE FROM app.note_highlights WHERE note_id = %s", (note_id,))
        cur.executemany(
            "INSERT INTO app.note_highlights (institution_id, student_id, note_id, start_at, "
            "end_at, style) VALUES (app.my_institution(), %s, %s, %s, %s, %s)",
            [(student_id, note_id, h["start"], h["end"], h["style"]) for h in highlights])
        return True


def delete_note(student_id, note_id):
    return _change(student_id, "DELETE FROM app.notes WHERE id = %s AND student_id = %s",
                   (note_id, student_id)) > 0


def add_interaction(student_id, role, message):
    _add(student_id, "chat_messages", student_id=student_id, role=role, message=message)


def get_interactions(student_id):
    return _all(student_id, "SELECT id, student_id, role, message, created_at "
                "FROM app.chat_messages WHERE student_id = %s ORDER BY id", (student_id,))


# ---- Practice quizzes ----

def add_asked_questions(student_id, topic, questions):
    with get_connection(student_id) as conn, conn.cursor() as cur:
        cur.executemany("INSERT INTO app.asked_questions (institution_id, student_id, topic, question) "
                        "VALUES (app.my_institution(), %s, %s, %s)",
                        [(student_id, topic, q) for q in questions])


def get_asked_questions(student_id, topic, limit=60):
    return [row["question"] for row in _all(
        student_id, "SELECT question FROM app.asked_questions WHERE student_id = %s "
        "AND lower(topic) = lower(%s) ORDER BY id DESC LIMIT %s", (student_id, topic, limit))]


def add_questions(person_id, quiz_id, questions):
    """The questions of a new quiz, with their correct answers kept apart."""
    with get_connection(person_id) as conn, conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO app.quiz_questions (institution_id, quiz_id, position, question, "
            "options) VALUES (app.my_institution(), %s, %s, %s, %s)", [
                (quiz_id, position, q["question"], json.dumps(q["options"]))
                for position, q in enumerate(questions, start=1)])
        cur.executemany(
            "INSERT INTO app.quiz_answer_keys (institution_id, question_id, answer, explanation) "
            "SELECT institution_id, id, %s, %s FROM app.quiz_questions "
            "WHERE quiz_id = %s AND position = %s", [
                (q["answer"], q["explanation"], quiz_id, position)
                for position, q in enumerate(questions, start=1)])


def add_quiz(student_id, topic, asked, questions, subject_id=None):
    """Save a practice quiz and return its ID."""
    with transaction():
        quiz_id = _add(student_id, "quizzes", kind="practice", owner_id=student_id, topic=topic,
                       subject_id=subject_id, asked=asked, status="open")
        add_questions(student_id, quiz_id, questions)
        return quiz_id


def get_quiz(student_id, quiz_id):
    """A practice quiz with its questions, correct answers and, once submitted, the answers
    given. For the server only: never send it to the browser as it is."""
    with get_connection(student_id) as conn:
        quiz = conn.execute(
            "SELECT q.id, q.topic, q.subject_id, q.asked, a.id AS attempt_id FROM app.quizzes q "
            "LEFT JOIN app.quiz_attempts a ON a.quiz_id = q.id AND a.student_id = q.owner_id "
            "WHERE q.id = %s AND q.owner_id = %s AND q.kind = 'practice'",
            (as_uuid(str(quiz_id)), student_id)).fetchone()
        if quiz is None:
            return None
        quiz["questions"] = conn.execute(
            "SELECT q.question, q.options, k.answer, k.explanation FROM app.quiz_questions q "
            "JOIN app.quiz_answer_keys k ON k.question_id = q.id WHERE q.quiz_id = %s "
            "ORDER BY q.position", (quiz["id"],)).fetchall()
        quiz["given"] = quiz["attempt_id"] and [r["given_answer"] for r in conn.execute(
            "SELECT given_answer FROM app.attempt_answers WHERE attempt_id = %s ORDER BY position",
            (quiz["attempt_id"],))]
        return quiz


def unfinished_quizzes(student_id, limit=20):
    with get_connection(student_id) as conn:
        return conn.execute(
            "SELECT q.id, q.topic, q.subject_id, q.created_at, "
            "(SELECT count(*) FROM app.quiz_questions x WHERE x.quiz_id = q.id) AS questions "
            "FROM app.quizzes q WHERE q.owner_id = %s AND q.kind = 'practice' "
            "AND NOT EXISTS (SELECT 1 FROM app.quiz_attempts a WHERE a.quiz_id = q.id) "
            "ORDER BY q.created_at DESC, q.id LIMIT %s", (student_id, limit)).fetchall()


def add_attempt(student_id, quiz_id, score, total, answers):
    """Save a submitted quiz. answers is a list of (question, given, correct answer).

    The database accepts one attempt per quiz and raises UniqueViolation for a second."""
    with transaction():
        attempt_id = _add(student_id, "quiz_attempts", quiz_id=quiz_id, student_id=student_id,
                          score=score, total=total)
        with get_connection(student_id) as conn, conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO app.attempt_answers (institution_id, attempt_id, student_id, position, "
                "question, given_answer, correct_answer, is_correct) "
                "VALUES (app.my_institution(), %s, %s, %s, %s, %s, %s, %s)",
                [(attempt_id, student_id, position, question, given, correct, given == correct)
                 for position, (question, given, correct) in enumerate(answers, start=1)])
        return attempt_id


def add_quiz_result(student_id, topic, score, total, mistakes=(), subject_id=None):
    """Save a result without its quiz. mistakes is a list of (question, given, correct)."""
    with transaction():
        quiz_id = add_quiz(student_id, topic, total, [], subject_id)
        return add_attempt(student_id, quiz_id, score, total, mistakes)


# A class quiz belongs to the subject that its course gave the student. The database shows its
# result only once faculty have released it
TAKEN = ("FROM app.quiz_attempts a JOIN app.quizzes q ON q.id = a.quiz_id "
         "LEFT JOIN app.study_subjects s ON s.enrolled_course_id = q.course_id "
         "AND s.student_id = a.student_id ")


def get_quiz_history(student_id, with_id=False):
    """Practice and class quizzes, the newest first. with_id adds the kind, and the quiz that can
    be opened again: results from the first app have no questions, so there it is empty."""
    more = ("CASE WHEN EXISTS (SELECT 1 FROM app.quiz_questions x WHERE x.quiz_id = q.id) "
            "THEN q.id END AS id, q.kind, " if with_id else "")
    return _all(student_id,
                f"SELECT {more}q.topic, a.score, a.total, a.submitted_at AS taken_at, "
                f"coalesce(q.subject_id, s.id) AS subject_id {TAKEN}"
                "WHERE a.student_id = %s ORDER BY a.id DESC", (student_id,))


def get_mistakes(student_id):
    return _all(student_id,
                "SELECT q.topic, coalesce(q.subject_id, s.id) AS subject_id, a.id AS quiz_id, "
                f"i.question, i.correct_answer {TAKEN}JOIN app.attempt_answers i ON i.attempt_id = a.id "
                "WHERE a.student_id = %s AND NOT i.is_correct ORDER BY i.id DESC", (student_id,))
