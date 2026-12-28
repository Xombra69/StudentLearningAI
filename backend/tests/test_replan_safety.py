"""A plan that cannot be made must leave the old plan exactly as it was."""
from datetime import date, datetime, time, timedelta

import pytest

from app.agents import subject_planner, time_agent
from app.database import db

NOW = datetime(2030, 1, 1, 9, 0)
EXAM = date(2030, 2, 10)


def make_plan(sid, subject, topics, exam=EXAM):
    return subject_planner.create_plan(sid, subject, topics, exam, 50, time(18, 0), 120, NOW)


def everything(sid):
    return db.get_all_tasks(sid), db.get_sessions(sid), db.list_subjects(sid)


@pytest.fixture
def planned(sid):
    db.add_subject(sid, "Graphs")
    make_plan(sid, db.list_subjects(sid)[0], ["Nodes", "Edges"])
    assert len(db.get_all_tasks(sid)) == 3
    return db.list_subjects(sid)[0]


@pytest.mark.parametrize("days", [-1, 0, 1, 2])
def test_exam_too_soon_keeps_the_old_plan(sid, planned, days):
    before = everything(sid)
    with pytest.raises(ValueError, match="too soon"):
        make_plan(sid, planned, ["Nodes", "Paths"], NOW.date() + timedelta(days=days))
    assert everything(sid) == before


def test_nothing_new_to_plan_keeps_the_old_plan(sid, planned):
    first = next(s for s in db.get_sessions(sid) if s["topic"] == "Nodes")
    db.complete_session(sid, first["id"], NOW)
    before = everything(sid)
    with pytest.raises(ValueError, match="already in progress"):
        make_plan(sid, planned, ["Nodes"])
    assert everything(sid) == before


@pytest.mark.parametrize("module, name", [
    (db, "add_task"), (time_agent, "replan"), (db, "replace_planned_for")])
def test_a_crash_half_way_keeps_the_old_plan(sid, planned, monkeypatch, module, name):
    before = everything(sid)

    def crash(*args, **kwargs):
        raise RuntimeError("crash")

    monkeypatch.setattr(module, name, crash)
    with pytest.raises(RuntimeError):
        make_plan(sid, planned, ["Paths"], EXAM + timedelta(days=5))
    assert everything(sid) == before


def test_planning_works_again_after_a_failure(sid, planned):
    with pytest.raises(ValueError):
        make_plan(sid, planned, ["Paths"], NOW.date())
    assert make_plan(sid, planned, ["Paths"])["removed"] == 3
    assert {t["title"] for t in db.get_all_tasks(sid)} == {"Graphs: Paths", "Graphs: revision"}
