"""Moving data: a made-up source, moved inside a transaction that is rolled back."""
import json
import os

import numpy as np
import pytest

from app.database import db, postgres
from scripts import move_data

NAME = f"Move test {os.getpid()}"


@pytest.fixture(scope="module")
def source(tmp_path_factory):
    folder = tmp_path_factory.mktemp("source")
    with move_data.using(folder / "student_learning.db"):
        db.init_db()
        one, two = db.add_student("One", "BSc"), db.add_student("Two — ünï", "MSc")
        maths = db.add_subject(one, "Maths")
        art = db.add_subject(two, "maths")
        with db.get_connection() as conn:
            conn.execute("UPDATE subjects SET exam_date = '2030-02-01' WHERE id = ?", (maths,))
            conn.execute("INSERT INTO tasks (id, student_id, title, deadline, minutes, status, topics, "
                         "subject_id, source, start_date) VALUES (7, ?, 'Plan', '2030-01-31', 60, "
                         "'pending', ?, ?, 'plan', '2030-01-01')",
                         (one, json.dumps(["Sets", "Gráphs"]), maths))
            conn.execute("INSERT INTO tasks (id, student_id, title, deadline, minutes) "
                         "VALUES (9, ?, 'Essay', '2030-01-31', 30)", (two,))
            conn.executemany(
                "INSERT INTO study_schedules (student_id, task_id, start_time, minutes, status, topic, "
                "completed_at) VALUES (?, ?, ?, 25, ?, ?, ?)",
                [(one, 7, "2026-12-28T00:10", "done", "Sets", "2026-12-28T00:35:10"),
                 (one, 7, "2030-01-01T23:50", "planned", "Gráphs", None),
                 (two, 9, "2026-12-01T10:00", "done", None, None)])
        db.add_quiz_result(one, "Sets", 4, 5, [("Q%s?", "", "b")], maths)
        db.add_quiz_result(one, "sets", 1, 5, [(f"Q{n}", "a", "b") for n in range(4)])
        db.add_quiz_result(two, "Art", 3, 3, [], art)
        db.save_note(one, "Note", "Line\n\n## “Quoted”")
        for student in (one, two, one):
            db.add_interaction(student, "user", "Hi 😀")
        with db.get_connection() as conn:
            conn.execute("INSERT INTO asked_questions (student_id, topic, question) "
                         "VALUES (?, 'Sets', 'Q1')", (one,))
    library = folder / "libraries" / str(one) / str(maths)
    library.mkdir(parents=True)
    (library / "b.txt").write_text("text")
    (library / "A.txt").write_text("more text")
    vectors = np.random.default_rng(1).normal(size=(8, 384)).astype(np.float32)
    chunks = [{"source": "b.txt" if n < 5 else "A.txt", "subject_id": maths, "page": 1,
               "text": f"Passage {n}"} for n in range(8)]
    (folder / "indexes").mkdir()
    np.savez(folder / "indexes" / f"{one}.npz", vectors=vectors, chunks=np.array(json.dumps(chunks)))
    return folder


@pytest.fixture(scope="module")
def moved(source, tmp_path_factory):
    folder = tmp_path_factory.mktemp("work")
    old, files = move_data.copy_original(source, folder), move_data.read_library(source)
    with postgres.connect("DATABASE_URL") as conn:
        ids = move_data.move(conn, old, files, NAME)

        def compare(name):
            work = folder / name
            work.mkdir()
            return [r[0] for r in move_data.compare(conn, old, files, ids, work) if r[1] != r[2]]
        yield conn, ids, compare
        conn.rollback()


def test_everything_matches(moved):
    assert moved[2]("same") == []


@pytest.mark.parametrize("name, sql, label", [
    ("score", "UPDATE app.quiz_attempts SET score = 0", "Profile 1: average score %"),
    ("time", "UPDATE app.study_sessions SET starts_at = starts_at + interval '1 minute'",
     "study_schedules (every value)"),
    ("lost", "DELETE FROM app.chat_messages", "interactions (rows)"),
    ("text", "UPDATE app.document_chunks SET content = content || '.'", "Passage text identical"),
    ("vector", "UPDATE app.document_chunks SET embedding = (SELECT embedding FROM "
     "app.document_chunks LIMIT 1)", "Search vectors identical")])
def test_a_difference_is_noticed(moved, name, sql, label):
    conn, ids, compare = moved
    with conn.transaction(force_rollback=True):
        conn.execute(f"{sql} WHERE institution_id = %s", (ids["institution"],))
        assert label in compare(name)


def test_removing_a_rehearsal_removes_only_that(moved):
    conn, ids, _ = moved
    with conn.transaction(force_rollback=True):
        other = conn.execute("INSERT INTO app.institutions (name) VALUES ('Keep me') "
                             "RETURNING id").fetchone()["id"]
        assert move_data.remove_rehearsal(conn, NAME) == 1
        left = {r["id"] for r in conn.execute("SELECT id FROM app.institutions")}
        assert other in left and ids["institution"] not in left
