import tempfile
from datetime import datetime
from pathlib import Path

from agents import time_agent
from database import db

now = datetime(2030, 1, 1, 17, 0)
done = {"status": "done", "minutes": 60, "start_time": "2030-01-01T10:00", "title": "A"}
old = {"status": "done", "minutes": 90, "start_time": "2029-12-31T10:00", "title": "A"}

print("Studied today:", time_agent.minutes_today([done, old], now))
print("Under limit:", time_agent.reminders([], [done], now, 120))
print("At limit:", time_agent.reminders([], [done], now, 60))
print("No limit given:", time_agent.reminders([], [done], now))

with tempfile.TemporaryDirectory() as folder:
    db.DB_PATH = Path(folder) / "test.db"
    db.init_db()
    sid = db.add_student("Test", "BSc")
    print("Default limit:", db.get_student(sid)["daily_limit"])
    db.set_daily_limit(sid, 90)
    print("Saved limit:", db.get_student(sid)["daily_limit"])
    db.init_db()   # running again must not fail or reset anything
    print("After restart:", db.get_student(sid)["daily_limit"])