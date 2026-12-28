import sqlite3
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path

from app.config import DB_PATH
from app.utils import clock

SCHEMA_PATH = Path(__file__).with_name("schema.sql")


# The connection of the transaction() in progress, if there is one
_open = ContextVar("open_connection", default=None)


@contextmanager
def transaction():
    """Make every database call inside the block succeed together or not at all."""
    with get_connection() as conn:
        token = _open.set(conn)
        try:
            yield
        finally:
            _open.reset(token)


@contextmanager
def get_connection():
    """Open the database, save changes if successful, then close it.

    Inside transaction() the shared connection is used, which saves at the end."""
    shared = _open.get()
    if shared is not None:
        yield shared
        return
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def _owns(conn, table, student_id, record_id):
    """table is always a fixed name from this file, never user input."""
    return conn.execute(f"SELECT 1 FROM {table} WHERE id = ? AND student_id = ?",
                        (record_id, student_id)).fetchone() is not None


def init_db():
    create_tables()
    migrate()


def create_tables():
    with get_connection() as conn:
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))


def add_student(name, course):
    with get_connection() as conn:
        cursor = conn.execute(
            "INSERT INTO students (name, course) VALUES (?, ?)", (name, course)
        )
        return cursor.lastrowid


def get_student(student_id):
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM students WHERE id = ?", (student_id,)
        ).fetchone()
        return dict(row) if row else None


def add_quiz_result(student_id, topic, score, total, mistakes=(), subject_id=None):
    """mistakes is a list of (question, given_answer, correct_answer)."""
    with get_connection() as conn:
        quiz_id = conn.execute(
            "INSERT INTO quiz_results (student_id, topic, score, total, subject_id) "
            "VALUES (?, ?, ?, ?, ?)",
            (student_id, topic, score, total, subject_id),
        ).lastrowid
        conn.executemany(
            "INSERT INTO incorrect_answers "
            "(quiz_id, question, given_answer, correct_answer) "
            "VALUES (?, ?, ?, ?)",
            [(quiz_id, *mistake) for mistake in mistakes],
        )
        conn.execute(
            "INSERT INTO topic_performance VALUES (?, ?, 1, ?, ?) "
            "ON CONFLICT(student_id, topic) DO UPDATE SET "
            "attempts = attempts + 1, "
            "correct = correct + excluded.correct, "
            "total = total + excluded.total",
            (student_id, topic, score, total),
        )
        return quiz_id


def get_topic_performance(student_id):
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM topic_performance WHERE student_id = ?", (student_id,)
        ).fetchall()
        return [dict(row) for row in rows]
    

def list_students():
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM students ORDER BY id").fetchall()
        return [dict(row) for row in rows]
    

def add_interaction(student_id, role, message):
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO interactions (student_id, role, message) VALUES (?, ?, ?)",
            (student_id, role, message),
        )


def get_interactions(student_id):
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM interactions WHERE student_id = ? ORDER BY id",
            (student_id,),
        ).fetchall()
        return [dict(row) for row in rows]

def get_quiz_history(student_id):
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT topic, score, total, taken_at, subject_id FROM quiz_results "
            "WHERE student_id = ? ORDER BY id DESC",
            (student_id,),
        ).fetchall()
        return [dict(row) for row in rows]


def get_mistakes(student_id):
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT q.topic, q.subject_id, q.id AS quiz_id, i.question, i.correct_answer "
            "FROM incorrect_answers i JOIN quiz_results q ON q.id = i.quiz_id "
            "WHERE q.student_id = ? ORDER BY i.id DESC",
            (student_id,),
        ).fetchall()
        return [dict(row) for row in rows]


def save_analysis(student_id, result):
    with get_connection() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO analysis_results (student_id, result) "
            "VALUES (?, ?)",
            (student_id, result),
        )


def add_task(student_id, title, deadline, minutes, subject_id=None,
             source=None, topics=None, start_date=None):
    """source is 'plan' or 'revision' for tasks made by Plan this subject."""
    with get_connection() as conn:
        return conn.execute(
            "INSERT INTO tasks (student_id, title, deadline, minutes, subject_id, "
            "source, topics, start_date) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (student_id, title, deadline, minutes, subject_id, source, topics,
             start_date)).lastrowid


def delete_plan_tasks(student_id, subject_id):
    """Remove a subject's generated tasks that have no finished session yet."""
    with get_connection() as conn:
        ids = [r["id"] for r in conn.execute(
            "SELECT id FROM tasks WHERE student_id = ? AND subject_id = ? "
            "AND status = 'pending' AND source IN ('plan', 'revision') "
            "AND NOT EXISTS (SELECT 1 FROM study_schedules s WHERE s.task_id = tasks.id "
            "AND s.status = 'done')", (student_id, subject_id))]
        conn.executemany("DELETE FROM study_schedules WHERE task_id = ?",
                         [(i,) for i in ids])
        conn.executemany("DELETE FROM tasks WHERE id = ?", [(i,) for i in ids])
        return len(ids)


def get_tasks(student_id):
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT t.*, t.minutes - COALESCE((SELECT SUM(minutes) FROM study_schedules "
            "WHERE task_id = t.id AND status = 'done'), 0) AS remaining "
            "FROM tasks t WHERE student_id = ? AND status = 'pending'",
            (student_id,)).fetchall()
        return [dict(row) for row in rows]


def get_sessions(student_id):
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT s.*, t.title, t.subject_id FROM study_schedules s "
            "JOIN tasks t ON t.id = s.task_id "
            "WHERE s.student_id = ? ORDER BY s.start_time", (student_id,)).fetchall()
        return [dict(row) for row in rows]


def replace_planned(student_id, sessions):
    with get_connection() as conn:
        conn.execute("DELETE FROM study_schedules WHERE student_id = ? "
                     "AND status = 'planned'", (student_id,))
        conn.executemany(
            "INSERT INTO study_schedules (student_id, task_id, start_time, minutes) "
            "VALUES (?, ?, ?, ?)",
            [(student_id, s["task_id"], s["start_time"], s["minutes"]) for s in sessions])


# Every change to an existing record names the student, so that nobody can change
# another student's record by guessing its ID. These functions return False if the
# student has no such record.

def complete_session(student_id, session_id, now=None):
    """Mark a session done and remember when it was finished."""
    finished = (now or clock.now()).isoformat(timespec="minutes")
    with get_connection() as conn:
        if not _owns(conn, "study_schedules", student_id, session_id):
            return False
        conn.execute("UPDATE study_schedules SET status = 'done', completed_at = ? "
                     "WHERE id = ? AND status != 'done'", (finished, session_id))
        conn.execute(
            "UPDATE tasks SET status = 'done' WHERE id = "
            "(SELECT task_id FROM study_schedules WHERE id = ?) AND minutes <= "
            "(SELECT SUM(minutes) FROM study_schedules "
            "WHERE task_id = tasks.id AND status = 'done')", (session_id,))
        return True


def save_note(student_id, title, content):
    with get_connection() as conn:
        return conn.execute(
            "INSERT INTO saved_notes (student_id, title, content) VALUES (?, ?, ?)",
            (student_id, title, content)).lastrowid


def get_notes(student_id):
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM saved_notes WHERE student_id = ? ORDER BY id DESC",
            (student_id,)).fetchall()
        return [dict(row) for row in rows]


def get_note(student_id, note_id):
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM saved_notes WHERE id = ? AND student_id = ?",
                           (note_id, student_id)).fetchone()
        return dict(row) if row else None


def set_highlights(student_id, note_id, highlights_json):
    with get_connection() as conn:
        return conn.execute(
            "UPDATE saved_notes SET highlights = ? WHERE id = ? AND student_id = ?",
            (highlights_json, note_id, student_id)).rowcount > 0


def delete_note(student_id, note_id):
    with get_connection() as conn:
        return conn.execute("DELETE FROM saved_notes WHERE id = ? AND student_id = ?",
                            (note_id, student_id)).rowcount > 0


def migrate():
    """Add columns introduced after the first version."""
    add_topic_columns()
    add_subject_columns()
    add_completed_column()
    add_highlights_column()
    with get_connection() as conn:
        columns = [r["name"] for r in conn.execute("PRAGMA table_info(students)")]
        if "daily_limit" not in columns:
            conn.execute(
                "ALTER TABLE students ADD COLUMN daily_limit INTEGER NOT NULL DEFAULT 120")
        if "avatar" not in columns:
            conn.execute(
                "ALTER TABLE students ADD COLUMN avatar TEXT NOT NULL DEFAULT 'fox'")


def set_avatar(student_id, avatar):
    with get_connection() as conn:
        conn.execute("UPDATE students SET avatar = ? WHERE id = ?",
                     (avatar, student_id))


def complete_task(student_id, task_id):
    """Mark a task done and drop its remaining planned sessions."""
    with get_connection() as conn:
        if not _owns(conn, "tasks", student_id, task_id):
            return False
        conn.execute("UPDATE tasks SET status = 'done' WHERE id = ?", (task_id,))
        conn.execute("DELETE FROM study_schedules WHERE task_id = ? "
                     "AND status = 'planned'", (task_id,))
        return True


def add_asked_questions(student_id, topic, questions):
    with get_connection() as conn:
        conn.executemany(
            "INSERT INTO asked_questions (student_id, topic, question) VALUES (?, ?, ?)",
            [(student_id, topic, q) for q in questions])


def get_asked_questions(student_id, topic, limit=60):
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT question FROM asked_questions WHERE student_id = ? "
            "AND lower(topic) = lower(?) ORDER BY id DESC LIMIT ?",
            (student_id, topic, limit)).fetchall()
        return [row["question"] for row in rows]


def set_daily_limit(student_id, minutes):
    with get_connection() as conn:
        conn.execute("UPDATE students SET daily_limit = ? WHERE id = ?",
                     (minutes, student_id))


def get_all_tasks(student_id):
    """Every task, finished or not, with the minutes already studied."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT t.*, COALESCE((SELECT SUM(minutes) FROM study_schedules "
            "WHERE task_id = t.id AND status = 'done'), 0) AS done_minutes "
            "FROM tasks t WHERE student_id = ? ORDER BY t.deadline, t.id",
            (student_id,)).fetchall()
        return [dict(row) for row in rows]


def add_topic_columns():
    """Columns that hold the topic of each study session."""
    with get_connection() as conn:
        for table, column in (("tasks", "topics"), ("study_schedules", "topic")):
            existing = [r["name"] for r in conn.execute(f"PRAGMA table_info({table})")]
            if column not in existing:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} TEXT")


def add_highlights_column():
    with get_connection() as conn:
        existing = [r["name"] for r in conn.execute("PRAGMA table_info(saved_notes)")]
        if "highlights" not in existing:
            conn.execute("ALTER TABLE saved_notes ADD COLUMN highlights TEXT")


def add_completed_column():
    """When a session was finished. Empty for sessions finished before this existed."""
    with get_connection() as conn:
        existing = [r["name"] for r in conn.execute("PRAGMA table_info(study_schedules)")]
        if "completed_at" not in existing:
            conn.execute("ALTER TABLE study_schedules ADD COLUMN completed_at TEXT")


def set_task_topics(student_id, task_id, topics_json):
    with get_connection() as conn:
        return conn.execute("UPDATE tasks SET topics = ? WHERE id = ? AND student_id = ?",
                            (topics_json, task_id, student_id)).rowcount > 0


def replace_planned_for(student_id, task_ids, sessions):
    """Replace the planned sessions of the given tasks only."""
    with get_connection() as conn:
        conn.executemany(
            "DELETE FROM study_schedules WHERE student_id = ? AND task_id = ? "
            "AND status = 'planned'",
            [(student_id, task_id) for task_id in task_ids])
        conn.executemany(
            "INSERT INTO study_schedules (student_id, task_id, start_time, minutes, topic) "
            "VALUES (?, ?, ?, ?, ?)",
            [(student_id, s["task_id"], s["start_time"], s["minutes"], s.get("topic"))
             for s in sessions])


def add_subject(student_id, name):
    with get_connection() as conn:
        return conn.execute(
            "INSERT INTO subjects (student_id, name) VALUES (?, ?)",
            (student_id, name)).lastrowid


def get_or_create_subject(student_id, name):
    with get_connection() as conn:
        row = conn.execute(
            "SELECT id FROM subjects WHERE student_id = ? AND name = ?",
            (student_id, name)).fetchone()
        if row:
            return row["id"]
        return conn.execute(
            "INSERT INTO subjects (student_id, name) VALUES (?, ?)",
            (student_id, name)).lastrowid


def list_subjects(student_id):
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM subjects WHERE student_id = ? ORDER BY name",
            (student_id,)).fetchall()
        return [dict(row) for row in rows]


def get_subject(student_id, subject_id):
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM subjects WHERE id = ? AND student_id = ?",
                           (subject_id, student_id)).fetchone()
        return dict(row) if row else None


def rename_subject(student_id, subject_id, name):
    with get_connection() as conn:
        return conn.execute("UPDATE subjects SET name = ? WHERE id = ? AND student_id = ?",
                            (name, subject_id, student_id)).rowcount > 0


def delete_subject(student_id, subject_id):
    """Remove a subject. Tasks and quiz history are kept, without a subject."""
    with get_connection() as conn:
        if not _owns(conn, "subjects", student_id, subject_id):
            return False
        conn.execute("UPDATE tasks SET subject_id = NULL WHERE subject_id = ?", (subject_id,))
        for table in ("quiz_results", "quizzes"):
            conn.execute(f"UPDATE {table} SET subject_id = NULL WHERE subject_id = ?",
                         (subject_id,))
        conn.execute("DELETE FROM subjects WHERE id = ?", (subject_id,))
        return True


def set_exam_date(student_id, subject_id, exam_date):
    """exam_date is 'YYYY-MM-DD', or None to clear it."""
    with get_connection() as conn:
        return conn.execute(
            "UPDATE subjects SET exam_date = ? WHERE id = ? AND student_id = ?",
            (exam_date, subject_id, student_id)).rowcount > 0


def add_subject_columns():
    """Columns that link tasks and quiz results to a subject."""
    with get_connection() as conn:
        for table in ("tasks", "quiz_results"):
            existing = [r["name"] for r in conn.execute(f"PRAGMA table_info({table})")]
            if "subject_id" not in existing:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN subject_id INTEGER")
        existing = [r["name"] for r in conn.execute("PRAGMA table_info(tasks)")]
        for column in ("source", "start_date"):          # used by Plan this subject
            if column not in existing:
                conn.execute(f"ALTER TABLE tasks ADD COLUMN {column} TEXT")
