from datetime import date

from psycopg.errors import ForeignKeyViolation

from app.core.errors import RuleError
from app.database import db
from app.utils import clock


def names(student_id):
    return {s["id"]: s["name"] for s in db.list_subjects(student_id)}


def _is_taken(student_id, name, except_id=None):
    return name.casefold() in {s["name"].casefold() for s in db.list_subjects(student_id)
                               if s["id"] != except_id}


def create(student_id, name):
    name = name.strip()
    if not name:
        raise RuleError("Enter a subject name.")
    if _is_taken(student_id, name):
        raise RuleError(f"You already have a subject called {name}.")
    return db.add_subject(student_id, name)


def rename(student_id, subject_id, name):
    name = name.strip()
    if not name or _is_taken(student_id, name, except_id=subject_id):
        raise RuleError("Choose a name you are not already using.")
    db.rename_subject(student_id, subject_id, name)


def share(student_id, subject_id, course_id):
    """Let the faculty of a course see the subject's practice results. None stops it."""
    try:
        db.set_course(student_id, subject_id, course_id)
    except ForeignKeyViolation:
        raise RuleError("You are not in this course. Open the page again.") from None


def exam_status(exam_date, today=None):
    """state is none, passed, today or ahead. urgency is high, medium or low."""
    if not exam_date:
        return {"state": "none", "days": None, "urgency": None}
    days = (date.fromisoformat(exam_date) - (today or clock.today())).days
    if days < 0:
        return {"state": "passed", "days": days, "urgency": None}
    if days == 0:
        return {"state": "today", "days": 0, "urgency": "high"}
    urgency = "high" if days <= 7 else "medium" if days <= 21 else "low"
    return {"state": "ahead", "days": days, "urgency": urgency}
