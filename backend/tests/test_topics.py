import json
from datetime import datetime, time, timedelta

import pytest

from app.agents import time_agent, topic_planner
from app.database import db

NOW = datetime(2030, 1, 1, 9, 0)


@pytest.mark.parametrize("reply, count, expected", [
    ('["Nodes and edges", "Link types", "Communities"]', 3,
     ["Nodes and edges", "Link types", "Communities"]),
    ('["Only one"]', 3, ["Only one", "Review: Social Web", "Review: Social Web"]),
    ("[]", 2, ["Social Web: part 1", "Social Web: part 2"]),
    (RuntimeError("AI is down"), 2, ["Social Web: part 1", "Social Web: part 2"]),
    (RuntimeError("AI is down"), 1, ["Social Web"]),
])
def test_topics_always_fill_the_sessions(monkeypatch, reply, count, expected):
    def ai(prompt, timeout=30):
        if isinstance(reply, Exception):
            raise reply
        return reply

    monkeypatch.setattr(topic_planner.retriever, "search",
                        lambda student_id, question, top_k=3, subject_id=None: [{"text": "n"}])
    monkeypatch.setattr(topic_planner, "ask_llm", ai)
    assert topic_planner.topics_for("Social Web", count, 1) == expected


def test_choosing_tasks_and_continuing_topics(sid):
    calls = []

    def maker(title, count):
        calls.append(title)
        return [f"{title} topic {n}" for n in range(1, count + 1)]

    def replan(task):
        time_agent.replan(sid, time(10, 0), 120, NOW, {task}, maker)

    def sessions_of(task):
        return [s for s in db.get_sessions(sid) if s["task_id"] == task]

    alpha = db.add_task(sid, "Alpha", "2030-01-03", 75)
    beta = db.add_task(sid, "Beta", "2030-01-03", 50)
    replan(beta)
    assert {s["title"] for s in db.get_sessions(sid)} == {"Beta"}
    beta_before = sessions_of(beta)

    replan(alpha)
    assert sessions_of(beta) == beta_before
    ordered = db.get_sessions(sid)
    for current, following in zip(ordered, ordered[1:]):
        end = (datetime.fromisoformat(current["start_time"])
               + timedelta(minutes=current["minutes"]))
        assert datetime.fromisoformat(following["start_time"]) >= end
    # Beta leaves 70 of today's 120 minutes, so Alpha needs a fourth, shorter session
    assert [s["topic"] for s in sessions_of(alpha)] == [
        "Alpha topic 1", "Alpha topic 2", "Alpha topic 3", "Review: Alpha"]

    db.complete_session(sid, sessions_of(alpha)[0]["id"], NOW)
    calls.clear()
    replan(alpha)
    assert [(s["topic"], s["status"]) for s in sessions_of(alpha)] == [
        ("Alpha topic 1", "done"), ("Alpha topic 2", "planned"),
        ("Alpha topic 3", "planned"), ("Review: Alpha", "planned")]
    assert calls == []                  # saved topics are reused
    task = next(t for t in db.get_all_tasks(sid) if t["id"] == alpha)
    assert json.loads(task["topics"]) == ["Alpha topic 1", "Alpha topic 2", "Alpha topic 3"]
