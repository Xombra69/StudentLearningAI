from app.agents import performance_agent
from app.database import db


def test_analysis_joins_topics_and_finds_recurring_mistakes(sid):
    db.add_quiz_result(sid, "Python", 1, 5, [("Q1", "a", "b")])
    db.add_quiz_result(sid, "python", 2, 5, [("Q2", "a", "b")])
    db.add_quiz_result(sid, "DBMS", 5, 5)
    result = performance_agent.analyse(sid)
    assert [(t["topic"].lower(), t["percent"], t["level"]) for t in result["topics"]] == [
        ("python", 30, "Weak"), ("dbms", 100, "Strong")]
    assert len(result["recurring"]) == 1
    assert sorted(result["revise"]) == ["Q1", "Q2"]
