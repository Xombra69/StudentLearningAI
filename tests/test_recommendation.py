import tempfile
from pathlib import Path

from agents import performance_agent, recommendation_agent
from database import db


def show(student_id):
    analysis = performance_agent.analyse(student_id)
    advice = recommendation_agent.recommend(
        student_id, analysis, find_source=lambda topic: "notes")
    print(advice["action"])


with tempfile.TemporaryDirectory() as folder:
    db.DB_PATH = Path(folder) / "test.db"
    db.init_db()
    sid = db.add_student("Test", "BSc")
    show(sid)
    db.add_quiz_result(sid, "Python", 1, 5, [("Q1", "a", "b")])
    show(sid)
    db.add_quiz_result(sid, "Python", 2, 5, [("Q2", "a", "b")])
    show(sid)
    db.add_quiz_result(sid, "Python", 5, 5)
    show(sid)

    other = db.add_student("Strong", "BSc")
    db.add_quiz_result(other, "DBMS", 5, 5)
    show(other)