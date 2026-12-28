from app.agents import performance_agent, recommendation_agent
from app.database import db


def action(student_id):
    analysis = performance_agent.analyse(student_id)
    return recommendation_agent.recommend(
        student_id, analysis, find_source=lambda topic: "notes")["action"]


def test_advice_follows_results(sid):
    assert action(sid) == "Practice"
    db.add_quiz_result(sid, "Python", 1, 5, [("Q1", "a", "b")])
    assert action(sid) == "Explanation"
    db.add_quiz_result(sid, "Python", 2, 5, [("Q2", "a", "b")])
    assert action(sid) == "Revision"
    db.add_quiz_result(sid, "Python", 5, 5)
    assert action(sid) == "Practice"


def test_strong_student_moves_on(sid):
    db.add_quiz_result(sid, "DBMS", 5, 5)
    assert action(sid) == "Progression"
