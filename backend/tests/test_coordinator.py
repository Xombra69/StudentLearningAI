from datetime import datetime

import pytest

from app.agents import quiz_agent, retrieval_agent
from app.coordinator import coordinator
from app.database import db

NOW = datetime(2030, 1, 1, 17, 0)


@pytest.fixture
def step(sid, monkeypatch):
    monkeypatch.setattr(
        retrieval_agent, "answer",
        lambda student_id, question, detailed=True, subject_id=None: {
            "answer": "retrieval", "sources": []})
    monkeypatch.setattr(
        quiz_agent, "generate_quiz",
        lambda topic, count, student_id=None, subject_id=None: [f"quiz {count}"])

    def run(minutes):
        decision = coordinator.plan(sid, minutes, NOW, lambda topic: "notes")
        output = coordinator.run(sid, decision)
        called = output.get("answer") or output.get("quiz")
        return decision["action"], called, bool(decision["break_notice"])
    return run


def test_activity_follows_results_and_free_time(sid, step):
    assert step(30) == ("Practice", None, False)
    db.add_quiz_result(sid, "Python", 1, 5, [("Q1", "a", "b")])
    assert step(30) == ("Explanation", "retrieval", False)
    db.add_quiz_result(sid, "Python", 2, 5, [("Q2", "a", "b")])
    assert step(30) == ("Revision", "retrieval", False)
    db.add_quiz_result(sid, "Python", 5, 5)
    assert step(15) == ("Practice", ["quiz 3"], False)
    assert step(5) == ("Revision", "retrieval", False)
    assert step(30) == ("Practice", ["quiz 5"], False)


def test_break_is_suggested_but_never_blocks(sid, step):
    for score, mistakes in ((1, [("Q1", "a", "b")]), (2, [("Q2", "a", "b")]), (5, [])):
        db.add_quiz_result(sid, "Python", score, 5, mistakes)
    task = db.add_task(sid, "Long task", "2030-01-02", 300)
    db.replace_planned_for(sid, [task], [{"task_id": task, "minutes": 240,
                              "start_time": "2030-01-01T10:00"}])
    db.complete_session(sid, db.get_sessions(sid)[0]["id"], NOW)
    assert step(30) == ("Practice", ["quiz 5"], True)


def test_little_time_without_mistakes_never_explains_nothing(sid, monkeypatch):
    """A topic from the study plan may have no quiz mistakes to review."""
    decision = {"action": "Practice", "topic": "Loops", "reason": "Next in your plan.",
                "source": None}
    monkeypatch.setattr(coordinator.recommendation_agent, "recommend",
                        lambda *args, **kwargs: dict(decision))
    assert coordinator.plan(sid, 5, NOW)["action"] == "Practice"
    asked = []
    monkeypatch.setattr(retrieval_agent, "answer",
                        lambda student_id, question, **kwargs: asked.append(question) or {})
    coordinator.run(sid, {**decision, "action": "Revision"})
    assert asked == ["Explain: Loops"]
