"""Checks of the database itself: its security rules, and moving data into it.

They use a small PostgreSQL on this computer. Add --supabase to check the real test
project instead. Everything is rolled back, so nothing is ever saved."""
import os
import sys
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.database import postgres  # noqa: E402


def pytest_addoption(parser):
    parser.addoption("--supabase", action="store_true", help="check the Supabase test project")


def pytest_configure(config):
    if not config.getoption("--supabase"):
        from scripts import local_postgres
        local_postgres.start()


RUN = os.getpid()       # keeps test files that run side by side from clashing
VECTOR = "[" + ",".join(["0.1"] * 384) + "]"


@pytest.fixture(scope="session")
def admin_conn():
    with postgres.connect("DATABASE_URL") as conn:
        yield conn
        conn.rollback()


@pytest.fixture(scope="session")
def w(admin_conn):
    """A small made-up world: two institutions with people, courses and records."""
    q = admin_conn.execute
    q("SET LOCAL search_path = app, extensions")

    def add(table, **values):
        columns = ", ".join(values)
        marks = ", ".join(["%s"] * len(values))
        row = q(f"INSERT INTO {table} ({columns}) VALUES ({marks}) RETURNING *",
                list(values.values())).fetchone()
        return row.get("id")

    w = SimpleNamespace(add=add, run=RUN)
    w.a, w.b = add("institutions", name="Test A"), add("institutions", name="Test B")
    for name, inst, role in [("admin", w.a, "admin"), ("teacher", w.a, "faculty"),
                             ("teacher2", w.a, "faculty"), ("s1", w.a, "student"),
                             ("s2", w.a, "student"), ("b_admin", w.b, "admin"),
                             ("b_teacher", w.b, "faculty"), ("b_student", w.b, "student")]:
        user = add("users", institution_id=inst, role=role, name=name,
                   email=f"{name}-{RUN}@test.invalid", firebase_uid=f"test-{name}-{RUN}")
        setattr(w, name, user)
        if role != "admin":
            add(f"{role}_profiles", user_id=user, institution_id=inst)
    w.c1 = add("courses", institution_id=w.a, code="T1", name="Course 1")
    w.c2 = add("courses", institution_id=w.a, code="T2", name="Course 2")
    w.cb = add("courses", institution_id=w.b, code="T1", name="Course B")
    for inst, course, teacher, student in [(w.a, w.c1, w.teacher, w.s1),
                                           (w.a, w.c2, w.teacher2, w.s2),
                                           (w.b, w.cb, w.b_teacher, w.b_student)]:
        add("course_faculty", institution_id=inst, course_id=course, faculty_id=teacher)
        add("enrolments", institution_id=inst, course_id=course, student_id=student)
    # Being enrolled gave everybody a subject. Student 1 gets their one of every kind below
    q("DELETE FROM study_subjects")

    # One private record of every kind for student 1
    own = {"institution_id": w.a, "student_id": w.s1}
    w.subject = add("study_subjects", **own, name="Private", course_id=w.c1)
    w.document = add("documents", **own, subject_id=w.subject, name="a.txt", kind="txt", size=1,
                     storage_path=f"test/{RUN}/a.txt")
    add("document_chunks", **own, document_id=w.document, page=1, position=1, content="x",
        embedding=VECTOR)
    w.task = add("tasks", **own, subject_id=w.subject, title="T", deadline="2030-01-01", minutes=30)
    add("study_sessions", **own, task_id=w.task, starts_at="2030-01-01T10:00Z", minutes=30)
    w.note = add("notes", **own, title="N", content="C")
    add("note_highlights", **own, note_id=w.note, start_at=0, end_at=1, style="yellow")
    add("chat_messages", **own, role="user", message="Hello")
    add("asked_questions", **own, topic="T", question="Q")
    mine = {"institution_id": w.a, "user_id": w.s1}
    w.job = add("jobs", **mine, kind="chat", params="{}", uses_ai=True)
    add("agent_runs", **mine, kind="chat", outcome="finished", seconds=1, calls=1,
        input_tokens=1, output_tokens=1)
    add("notifications", **mine, kind="exam", title="T", unique_key="k")
    add("device_tokens", **mine, token=f"test-{RUN}")

    # Official records of course 1
    course = {"institution_id": w.a, "course_id": w.c1}
    w.exam = add("exams", **course, name="Mid", type="written", max_marks=50)
    w.hidden_exam = add("exams", **course, name="Final", type="written", max_marks=100)
    marks = {**course, "student_id": w.s1, "entered_by": w.teacher}
    w.mark = add("exam_marks", **marks, exam_id=w.exam, marks=40, published=True)
    w.hidden_mark = add("exam_marks", **marks, exam_id=w.hidden_exam, marks=90)
    w.assignment = add("assignments", **course, created_by=w.teacher, title="A",
                       due_at="2030-01-01T10:00Z", max_marks=10)
    add("assignment_submissions", **course, assignment_id=w.assignment, student_id=w.s1, marks=5)
    w.attendance = add("attendance", **course, student_id=w.s1, day="2026-01-05", present=True,
                       entered_by=w.teacher)
    add("announcements", **course, author_id=w.teacher, title="A", body="B")

    def quiz(**values):
        quiz_id = add("quizzes", institution_id=w.a, topic="Q", asked=1, **values)
        question = add("quiz_questions", institution_id=w.a, quiz_id=quiz_id, position=1,
                       question="?", options='["a", "b"]')
        add("quiz_answer_keys", institution_id=w.a, question_id=question, answer="a")
        return quiz_id

    w.practice = quiz(kind="practice", owner_id=w.s1, status="open", subject_id=w.subject)
    w.open = quiz(kind="class", owner_id=w.teacher, course_id=w.c1, status="open")
    w.draft = quiz(kind="class", owner_id=w.teacher, course_id=w.c1, status="draft")
    w.attempt = add("quiz_attempts", institution_id=w.a, quiz_id=w.practice, student_id=w.s1,
                    score=0, total=1)
    add("attempt_answers", institution_id=w.a, attempt_id=w.attempt, student_id=w.s1, position=1,
        question="?", given_answer="b", correct_answer="a", is_correct=False)
    # The records above also made notifications. Keep one, as for every other private record
    q("DELETE FROM notifications WHERE user_id = %s AND unique_key <> 'k'", (w.s1,))
    return w


@pytest.fixture
def root(admin_conn, w):
    """The administrator login, for arranging things. Undone after each test."""
    with admin_conn.transaction(force_rollback=True):
        yield admin_conn.execute


@pytest.fixture
def acting(admin_conn, root):
    """with acting(user) as q: q("SELECT ...") runs as the API on behalf of that user."""
    @contextmanager
    def run(user):
        with admin_conn.transaction():
            admin_conn.execute("SELECT set_config('app.user_id', %s, true), "
                               "set_config('role', 'app_backend', true)",
                               ("" if user is None else str(user),))
            yield admin_conn.execute
            admin_conn.execute("RESET ROLE")
    return run
