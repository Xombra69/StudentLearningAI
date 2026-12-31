"""Shared by the database tests."""
import pytest

PRIVATE = ["study_subjects", "documents", "document_chunks", "tasks", "study_sessions", "notes",
           "note_highlights", "chat_messages", "asked_questions", "jobs", "agent_runs",
           "notifications", "device_tokens", "quiz_attempts", "attempt_answers"]
OFFICIAL = ["exams", "exam_marks", "assignments", "assignment_submissions", "announcements",
            "attendance"]
OTHERS = ["s2", "teacher", "teacher2", "admin", "b_admin", "b_teacher", "b_student"]


def counts(q, tables):
    sql = " UNION ALL ".join(f"SELECT '{t}' AS t, count(*) AS n FROM app.{t}" for t in tables)
    return {r["t"]: r["n"] for r in q(sql)}


def refused(acting, user, error, sql, params=()):
    with pytest.raises(error):
        with acting(user) as q:
            q(sql, params)
