import json
from datetime import timedelta
from types import SimpleNamespace

import pytest

from app.agents import performance_agent
from app.database import db
from app.utils import clock


@pytest.fixture
def s(sid):
    """Graphs has one studied topic and two quizzes; Cooking has one quiz."""
    graphs, cooking = db.add_subject(sid, "Graphs"), db.add_subject(sid, "Cooking")
    soon = clock.now() + timedelta(hours=3)
    due = (clock.today() + timedelta(days=5)).isoformat()
    revise = db.add_task(sid, "Revise graphs", due, 100, graphs)
    boil = db.add_task(sid, "Boil rice", due, 30, cooking)
    db.add_task(sid, "No subject task", due, 30)
    db.set_task_topics(sid, revise, json.dumps(["Nodes", "Edges", "Paths", "Cycles"]))
    db.set_task_topics(sid, boil, json.dumps(["Rice", "Water"]))
    db.replace_planned_for(sid, [revise], [
        {"task_id": revise, "minutes": 25, "topic": "Nodes",
         "start_time": (soon - timedelta(hours=1)).isoformat(timespec="minutes")},
        {"task_id": revise, "minutes": 25, "topic": "Edges",
         "start_time": soon.isoformat(timespec="minutes")}])
    db.complete_session(sid, db.get_sessions(sid)[0]["id"])
    db.add_quiz_result(sid, "Edges", 4, 5, [], graphs)
    db.add_quiz_result(sid, "paths", 1, 5, [("Q", "a", "b")], graphs)
    db.add_quiz_result(sid, "Rice", 5, 5, [], cooking)
    return SimpleNamespace(sid=sid, graphs=graphs, cooking=cooking, boil=boil, soon=soon)


def test_tasks_and_sessions_know_their_subject(s):
    assert {t["title"]: t["subject_id"] for t in db.get_tasks(s.sid)} == {
        "Revise graphs": s.graphs, "Boil rice": s.cooking, "No subject task": None}
    assert {x["subject_id"] for x in db.get_sessions(s.sid)} == {s.graphs}


def test_topic_mastery(s):
    def mastery(subject):
        return [(r["topic"], r["status"], r["percent"])
                for r in performance_agent.mastery(s.sid, subject)]

    assert mastery(s.graphs) == [("Nodes", "Studied", None), ("Edges", "Mastered", 80),
                                 ("Paths", "Quizzed", 20), ("Cycles", "Not started", None)]
    assert mastery(s.cooking) == [("Rice", "Mastered", 100), ("Water", "Not started", None)]
    db.complete_task(s.sid, s.boil)
    assert mastery(s.cooking) == [("Rice", "Mastered", 100), ("Water", "Studied", None)]


def test_analysis_by_subject(s):
    def topics(*subject):
        return [t["topic"] for t in performance_agent.analyse(s.sid, *subject)["topics"]]

    assert topics() == ["paths", "Edges", "Rice"]
    assert topics(s.graphs) == ["paths", "Edges"]
    assert topics(s.cooking) == ["Rice"]
    assert performance_agent.analyse(s.sid, s.cooking)["revise"] == []


def test_dashboard_numbers(s):
    info = performance_agent.subject_summary(s.sid, s.graphs)
    assert (info["mastered"], info["total"], info["quiz_average"], info["quizzes"],
            info["pending_tasks"]) == (1, 4, 50, 2, 1)
    assert info["next_session"] == s.soon.isoformat(timespec="minutes")
    empty = performance_agent.subject_summary(s.sid, db.add_subject(s.sid, "Empty"))
    assert (empty["total"], empty["quiz_average"], empty["next_session"]) == (0, None, None)


def test_exam_date_can_be_set_and_cleared(s):
    def exam():
        return next(x["exam_date"] for x in db.list_subjects(s.sid) if x["id"] == s.graphs)

    db.set_exam_date(s.sid, s.graphs, "2031-05-01")
    assert exam() == "2031-05-01"
    db.set_exam_date(s.sid, s.graphs, None)
    assert exam() is None


def test_deleting_a_subject_keeps_history(s):
    db.delete_subject(s.sid, s.graphs)
    assert [t["subject_id"] for t in db.get_tasks(s.sid) if t["title"] == "Revise graphs"] == [None]
    assert {q["topic"]: q["subject_id"] for q in db.get_quiz_history(s.sid)} == {
        "Edges": None, "Rice": s.cooking, "paths": None}
