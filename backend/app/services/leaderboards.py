"""Points for taking part, compared among the students of a subject who chose to join."""
from app.database import db


def read(student_id):
    with db.get_connection(student_id) as conn:
        joined = conn.execute("SELECT leaderboard FROM app.student_profiles WHERE user_id = %s",
                              (student_id,)).fetchone()["leaderboard"]
        courses = conn.execute("SELECT id, code, name FROM app.courses "
                               "ORDER BY term DESC, lower(code), id").fetchall()
        rows = conn.execute("SELECT * FROM app.leaderboards()").fetchall()
    boards = []
    for course in courses:
        here = [r for r in rows if r["course_id"] == course["id"]]
        mine = next(r for r in here if r["me"])
        boards.append({**course, "mine": mine, "members": mine["members"],
                       "rows": here if joined else []})
    return {"joined": joined, "boards": boards}


def join(student_id, joined):
    with db.get_connection(student_id) as conn:
        conn.execute("UPDATE app.student_profiles SET leaderboard = %s WHERE user_id = %s",
                     (joined, student_id))
    return read(student_id)
