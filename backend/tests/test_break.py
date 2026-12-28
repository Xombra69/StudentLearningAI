from datetime import datetime

from app.agents import time_agent
from app.database import db

NOW = datetime(2030, 1, 1, 17, 0)
DONE = {"status": "done", "minutes": 60, "start_time": "2030-01-01T10:00", "title": "A"}
OLD = {"status": "done", "minutes": 90, "start_time": "2029-12-31T10:00", "title": "A"}


def test_only_todays_minutes_count():
    assert time_agent.minutes_today([DONE, OLD], NOW) == 60


def test_break_reminder_appears_at_the_limit():
    assert time_agent.reminders([], [DONE], NOW, 120) == []
    assert time_agent.reminders([], [DONE], NOW, 60) == [
        "You studied 60 min today (limit 60). Take a break!"]
    assert time_agent.reminders([], [DONE], NOW) == []


def test_daily_limit_is_saved_and_survives_a_restart(sid):
    assert db.get_student(sid)["daily_limit"] == 120
    db.set_daily_limit(sid, 90)
    db.init_db()
    assert db.get_student(sid)["daily_limit"] == 90
