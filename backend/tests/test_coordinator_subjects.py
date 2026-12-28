import json
from datetime import datetime, timedelta

import pytest

from app.agents import quiz_agent, retrieval_agent
from app.coordinator import coordinator
from app.database import db

NOW = datetime(2030, 1, 1, 10, 0)
TODAY = NOW.date()


def topics_of(name):
    return [f"{name} topic 1", f"{name} topic 2"]


def add_subject(sid, name, exam_in):
    subject = db.add_subject(sid, name)
    if exam_in is not None:
        db.set_exam_date(sid, subject, (TODAY + timedelta(days=exam_in)).isoformat())
    task = db.add_task(sid, f"{name} plan", "2030-03-01", 50, subject, "plan",
                       json.dumps(topics_of(name)))
    return subject, task


@pytest.fixture
def calls(monkeypatch):
    seen = {}
    monkeypatch.setattr(
        retrieval_agent, "answer",
        lambda student_id, question, detailed=True, subject_id=None: (
            seen.update(answer=(question, subject_id))
            or {"answer": "Explained.", "sources": []}))
    monkeypatch.setattr(
        quiz_agent, "generate_quiz",
        lambda topic, count, student_id=None, subject_id=None: (
            seen.update(quiz=(topic, subject_id)) or ["question"]))
    return seen


def test_nearest_exam_comes_first(sid):
    ids = {name: add_subject(sid, name, exam)[0] for name, exam in (
        ("Alpha", 10), ("Beta", 30), ("Done", 2), ("Gamma", None), ("Past", -3))}

    def master(name):
        for topic in topics_of(name):
            db.add_quiz_result(sid, topic, 5, 5, [], ids[name])

    def chosen():
        focus = coordinator.pick_subject(sid, TODAY)
        return focus[1]["name"] if focus else None

    master("Done")
    assert chosen() == "Alpha"          # finished subjects are ignored
    master("Alpha")
    assert chosen() == "Beta"
    master("Beta")
    assert chosen() == "Gamma"          # no exam dates left; Past is over
    master("Gamma")
    master("Past")
    assert chosen() is None


def test_following_the_plan_inside_a_subject(sid, calls):
    subject, task = add_subject(sid, "Alpha", 10)

    def step():
        decision = coordinator.plan(sid, 30, NOW, lambda topic: "notes.docx")
        output = coordinator.run(sid, decision)
        return (decision["action"], decision["topic"], decision["subject"]), decision, output

    chosen, decision, _ = step()
    assert chosen == ("Explanation", "Alpha topic 1", "Alpha")
    assert calls["answer"] == ("Explain Alpha topic 1", subject)
    assert decision["log"][0] == "Coordinator: focused on Alpha (exam in 10 days)"

    db.replace_planned_for(sid, [task], [
        {"task_id": task, "minutes": 25, "topic": "Alpha topic 1",
         "start_time": "2030-01-01T08:00"}])
    db.complete_session(sid, db.get_sessions(sid)[0]["id"], NOW)
    chosen, _, output = step()
    assert chosen == ("Practice", "Alpha topic 1", "Alpha")
    assert calls["quiz"] == ("Alpha topic 1", subject)
    assert output["quiz"] == ["question"]

    db.add_quiz_result(sid, "Alpha topic 1", 5, 5, [], subject)
    assert step()[0] == ("Explanation", "Alpha topic 2", "Alpha")
    db.add_quiz_result(sid, "Alpha topic 2", 1, 5, [("Q", "a", "b")], subject)
    assert step()[0] == ("Explanation", "Alpha topic 2", "Alpha")
    db.add_quiz_result(sid, "Alpha topic 2", 5, 5, [], subject)      # average 60%
    assert step()[0] == ("Practice", "Alpha topic 2", "Alpha")
    for _ in range(2):
        db.add_quiz_result(sid, "Alpha topic 2", 5, 5, [], subject)  # average 80%
    assert step()[0] == ("Progression", None, None)


def test_student_without_a_plan(sid):
    decision = coordinator.plan(sid, 30, NOW, lambda topic: "notes.docx")
    assert (decision["action"], decision["subject"]) == ("Practice", None)
    assert decision["log"][0] == "Coordinator: no subject plan yet, looked at all subjects"
