"""Study time counts on the day a session is finished, in India time."""
from datetime import datetime, time, timezone

import pytest

from app.agents import time_agent
from app.database import db
from app.utils import clock

TODAY = datetime(2030, 1, 5, 17, 0)
TOMORROW = datetime(2030, 1, 6, 9, 0)


def plan_session(sid, start_time, task_minutes=100):
    task = db.add_task(sid, "Task", "2030-01-20", task_minutes)
    db.replace_planned_for(sid, [task], [
        {"task_id": task, "minutes": 25, "start_time": start_time, "topic": "T"}])
    return db.get_sessions(sid)[0]["id"]


@pytest.mark.parametrize("scheduled", ["2030-01-09T18:00", "2030-01-03T18:00",
                                       "2030-01-05T18:00"])
def test_counts_on_the_day_it_was_finished(sid, scheduled):
    db.complete_session(sid, plan_session(sid, scheduled), TODAY)
    sessions = db.get_sessions(sid)
    assert time_agent.minutes_today(sessions, TODAY) == 25
    assert time_agent.minutes_today(sessions, TOMORROW) == 0
    if scheduled[:10] != "2030-01-05":
        on_scheduled_day = datetime.fromisoformat(scheduled)
        assert time_agent.minutes_today(sessions, on_scheduled_day) == 0


def test_marking_done_twice_keeps_the_first_finish_time(sid):
    session = plan_session(sid, "2030-01-05T18:00")
    db.complete_session(sid, session, TODAY)
    db.complete_session(sid, session, TOMORROW)
    assert db.get_sessions(sid)[0]["completed_at"] == "2030-01-05T17:00"


def test_finish_time_defaults_to_now(sid, monkeypatch):
    monkeypatch.setattr(clock, "now", lambda: TODAY)
    db.complete_session(sid, plan_session(sid, "2030-01-09T18:00"))
    assert db.get_sessions(sid)[0]["completed_at"] == "2030-01-05T17:00"


def test_finishing_early_uses_up_todays_limit(sid):
    db.complete_session(sid, plan_session(sid, "2030-01-09T18:00"), TODAY)
    time_agent.replan(sid, time(18, 0), 50, TODAY, topic_maker=lambda t, n: ["x"] * n)
    today = [s for s in db.get_sessions(sid) if s["status"] == "planned"
             and s["start_time"].startswith("2030-01-05")]
    assert sum(s["minutes"] for s in today) == 25


def test_old_database_is_upgraded_without_losing_sessions(sid):
    session = plan_session(sid, "2030-01-05T18:00")
    with db.get_connection() as conn:       # as it was before finish times existed
        conn.execute("UPDATE study_schedules SET status = 'done' WHERE id = ?", (session,))
        conn.execute("ALTER TABLE study_schedules DROP COLUMN completed_at")
    db.init_db()
    db.init_db()                            # running twice is harmless
    sessions = db.get_sessions(sid)
    assert len(sessions) == 1 and sessions[0]["completed_at"] is None
    assert time_agent.minutes_today(sessions, TODAY) == 25    # scheduled day is used


def test_clock_is_india_time_whatever_the_server_uses(monkeypatch):
    class LateEveningInLondon(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2030, 1, 4, 20, 0, tzinfo=timezone.utc).astimezone(tz)

    monkeypatch.setattr(clock, "datetime", LateEveningInLondon)
    assert clock.now() == datetime(2030, 1, 5, 1, 30)
    assert clock.today().isoformat() == "2030-01-05"
