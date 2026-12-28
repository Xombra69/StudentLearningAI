from datetime import date, datetime, time

import pytest

from app.agents import subject_planner, time_agent
from app.database import db

TODAY = date(2030, 1, 1)
NOW = datetime(2030, 1, 1, 9, 0)
EXAM = date(2030, 2, 10)
TOPICS = ["Nodes", "Edges", "Paths", "Cycles"]


def test_topics_are_spread_before_the_exam():
    specs, stats = subject_planner.plan_specs("Graphs", TOPICS, date(2030, 1, 31), TODAY, 50, 120)
    assert [(s["title"], s["start_date"], s["deadline"], s["minutes"], s["topics"])
            for s in specs] == [
        ("Graphs: Nodes", "2030-01-01", "2030-01-07", 50, ["Nodes", "Nodes"]),
        ("Graphs: Edges", "2030-01-07", "2030-01-13", 50, ["Edges", "Edges"]),
        ("Graphs: Paths", "2030-01-13", "2030-01-19", 50, ["Paths", "Paths"]),
        ("Graphs: Cycles", "2030-01-19", "2030-01-25", 50, ["Cycles", "Cycles"]),
        ("Graphs: revision", "2030-01-25", "2030-01-30", 50,
         ["Revision: Nodes", "Revision: Paths"])]
    assert stats == {"total": 250, "capacity": 3600, "revision_days": 6}


def test_exam_must_be_three_days_away():
    with pytest.raises(ValueError, match="at least 3 days away"):
        subject_planner.plan_specs("Graphs", ["A"], date(2030, 1, 3), TODAY, 50, 120)
    assert subject_planner.plan_specs("Graphs", ["A"], date(2030, 1, 4), TODAY, 50, 120)


def test_crowded_plan():
    specs, stats = subject_planner.plan_specs(
        "Graphs", list("ABCDEFGH"), date(2030, 1, 6), TODAY, 100, 120)
    assert [s["deadline"][-2:] for s in specs[:-1]] == [
        "02", "02", "03", "03", "04", "04", "05", "05"]
    assert (stats["total"], stats["capacity"]) == (900, 600)


def test_syllabus_comes_from_the_notes(monkeypatch):
    monkeypatch.setattr(subject_planner.retriever, "search",
                        lambda student_id, question, top_k=3, subject_id=None: (
                            [{"text": "notes"}] if subject_id == 1 else []))
    replies = iter(['["Nodes", "Edges", "nodes", "Paths", "Cycles", "Trees"]',
                    'Sure! ["Only one"] Hope that helps.'])
    monkeypatch.setattr(subject_planner, "ask_llm", lambda prompt, timeout=30: next(replies))
    subject = {"id": 1, "name": "Graphs"}
    assert subject_planner.syllabus_for(1, subject, 4) == TOPICS
    assert subject_planner.syllabus_for(1, subject, 4) == ["Only one"]
    with pytest.raises(ValueError, match="no study material"):
        subject_planner.syllabus_for(1, {"id": 2, "name": "Empty"}, 4)


@pytest.mark.parametrize("start_date, first", [
    ("2030-01-05", "2030-01-05T18:00"), (None, "2030-01-01T18:00")])
def test_scheduler_respects_start_dates(start_date, first):
    task = {"id": 1, "title": "T", "deadline": "2030-01-10", "remaining": 50,
            "start_date": start_date}
    sessions, _ = time_agent.build_schedule([task], NOW, time(18, 0), 120)
    assert sessions[0]["start_time"] == first


@pytest.fixture
def subject(sid):
    db.add_subject(sid, "Graphs")
    return db.list_subjects(sid)[0]


def create(sid, subject, topics, exam=EXAM, minutes=50):
    return subject_planner.create_plan(sid, subject, topics, exam, minutes,
                                       time(18, 0), 120, NOW)


def short_titles(sid):
    return sorted(t["title"].split(": ")[1] for t in db.get_all_tasks(sid))


def test_creating_a_plan(sid, subject):
    result = create(sid, subject, TOPICS)
    assert {k: result[k] for k in ("tasks", "sessions", "removed", "skipped", "unscheduled")} == {
        "tasks": 5, "sessions": 10, "removed": 0, "skipped": 0, "unscheduled": {}}
    assert db.list_subjects(sid)[0]["exam_date"] == "2030-02-10"
    tasks = {t["id"]: t for t in db.get_all_tasks(sid)}
    assert sorted(t["source"] for t in tasks.values()) == ["plan"] * 4 + ["revision"]
    sessions = db.get_sessions(sid)
    for s in sessions:
        task = tasks[s["task_id"]]
        assert task["start_date"] <= s["start_time"][:10] <= task["deadline"]
    assert sessions[-1]["title"] == "Graphs: revision"
    assert [s["topic"] for s in sessions if s["title"] == "Graphs: Nodes"] == ["Nodes", "Nodes"]
    assert [s["topic"] for s in sessions if s["title"] == "Graphs: revision"] == [
        "Revision: Nodes", "Revision: Paths"]


def test_planning_again_keeps_progress(sid, subject):
    create(sid, subject, TOPICS)
    first = next(s for s in db.get_sessions(sid) if s["topic"] == "Nodes")
    db.complete_session(sid, first["id"], NOW)
    again = create(sid, subject, TOPICS + ["Trees"])
    assert (again["removed"], again["skipped"], again["tasks"]) == (4, 1, 5)
    assert short_titles(sid) == ["Cycles", "Edges", "Nodes", "Paths", "Trees", "revision"]
    assert [s["topic"] for s in db.get_sessions(sid) if s["status"] == "done"] == ["Nodes"]


def test_empty_topic_list_is_refused(sid, subject):
    with pytest.raises(ValueError, match="Add at least one topic"):
        create(sid, subject, ["  "])


def test_impossible_plan_is_flagged(sid, subject):
    result = create(sid, subject, list("ABCDEF"), date(2030, 1, 5), 100)
    assert result["total"] > result["capacity"]
    assert result["unscheduled"]
