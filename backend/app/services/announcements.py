"""Announcements. Faculty write to the courses they teach, and administrators to one course or
the whole college. The database decides who sees them, and notifies the students."""
from app.core.errors import NotFound, RuleError
from app.database import db

SHOWN = 100


def newest(person_id):
    with db.get_connection(person_id) as conn:
        rows = conn.execute(
            "SELECT a.id, a.course_id, c.code || ' · ' || c.name AS course, a.title, a.body, "
            "a.author_name AS author, a.created_at FROM app.announcements a "
            "LEFT JOIN app.courses c ON c.id = a.course_id ORDER BY a.id DESC LIMIT %s",
            (SHOWN,)).fetchall()
    return [db.plain(r) for r in rows]


def post(person, title, body, course_id=None):
    """course_id None means the whole college."""
    if course_id is None and person["role"] != "admin":
        raise RuleError("Choose one of your subjects.")
    with db.get_connection(person["id"]) as conn:
        if course_id is not None and not conn.execute(
                "SELECT 1 FROM app.courses WHERE id = %s", (course_id,)).fetchone():
            raise NotFound("Subject")
        conn.execute("INSERT INTO app.announcements (institution_id, course_id, author_id, title, "
                     "body) VALUES (app.my_institution(), %s, %s, %s, %s)",
                     (course_id, person["id"], title, body))
    return newest(person["id"])


def remove(person_id, announcement_id):
    """Also removes the notifications about it."""
    with db.get_connection(person_id) as conn:
        if not conn.execute("DELETE FROM app.announcements WHERE id = %s",
                            (announcement_id,)).rowcount:
            raise NotFound("Announcement")
