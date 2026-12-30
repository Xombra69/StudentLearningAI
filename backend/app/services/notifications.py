"""A student's notifications. The database writes them itself when something is published."""
from app.database import db

SHOWN = 50


def newest(student_id):
    with db.get_connection(student_id) as conn:
        rows = conn.execute(
            "SELECT id, kind, title, body, link, created_at, read_at IS NOT NULL AS read "
            "FROM app.notifications WHERE user_id = %s ORDER BY id DESC LIMIT %s",
            (student_id, SHOWN)).fetchall()
        unread = conn.execute("SELECT count(*) AS n FROM app.notifications "
                              "WHERE user_id = %s AND read_at IS NULL", (student_id,)).fetchone()["n"]
    return {"unread": unread, "items": [db.plain(r) for r in rows]}


def mark_read(student_id, newest_id):
    """Everything up to this one. News that arrived in the meantime stays unread."""
    with db.get_connection(student_id) as conn:
        conn.execute("UPDATE app.notifications SET read_at = now() "
                     "WHERE user_id = %s AND id <= %s AND read_at IS NULL", (student_id, newest_id))
