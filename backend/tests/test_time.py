from datetime import datetime, time

from app.agents import time_agent
from app.database import db

NOW = datetime(2030, 1, 1, 17, 0)
A = {"id": 1, "title": "A", "deadline": "2030-01-02", "remaining": 100}
B = {"id": 2, "title": "B", "deadline": "2030-01-02", "remaining": 200}


def test_schedule_respects_the_daily_limit():
    sessions, left = time_agent.build_schedule([A], NOW, time(18, 0), 60)
    assert (len(sessions), left) == (5, {})
    per_day = {}
    for s in sessions:
        per_day[s["start_time"][:10]] = per_day.get(s["start_time"][:10], 0) + s["minutes"]
    assert per_day == {"2030-01-01": 60, "2030-01-02": 40}


def test_work_that_does_not_fit_is_reported():
    assert time_agent.build_schedule([A, B], NOW, time(18, 0), 60)[1] == {"B": 180}
    late = datetime(2030, 1, 2, 17, 0)
    assert time_agent.build_schedule([A], late, time(18, 0), 60)[1] == {"A": 40}


def test_reminders_for_deadlines_and_sessions():
    sessions, _ = time_agent.build_schedule([A], NOW, time(18, 0), 60)
    planned = [{**sessions[0], "status": "planned"}]
    assert time_agent.reminders([A], planned, datetime(2030, 1, 1, 17, 50)) == [
        "Due in 1 day(s): A", "Study session at 18:00: A"]


def test_task_finishes_with_its_last_session(sid):
    db.add_task(sid, "C", "2030-01-02", 50)
    time_agent.replan(sid, time(18, 0), 60, NOW, topic_maker=lambda title, n: ["x"] * n)
    sessions = db.get_sessions(sid)
    assert len(sessions) == 2
    db.complete_session(sid, sessions[0]["id"], NOW)
    assert len(db.get_tasks(sid)) == 1
    db.complete_session(sid, sessions[1]["id"], NOW)
    assert db.get_tasks(sid) == []
