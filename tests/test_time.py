import tempfile
from datetime import datetime, time
from pathlib import Path

from agents import time_agent
from database import db

now = datetime(2030, 1, 1, 17, 0)
a = {"id": 1, "title": "A", "deadline": "2030-01-02", "remaining": 100}
b = {"id": 2, "title": "B", "deadline": "2030-01-02", "remaining": 200}

sessions, left = time_agent.build_schedule([a], now, time(18, 0), 60)
print("Sessions:", len(sessions), "Unscheduled:", left)
print("Too much work:", time_agent.build_schedule([a, b], now, time(18, 0), 60)[1])
late = datetime(2030, 1, 2, 17, 0)
print("Fell behind:", time_agent.build_schedule([a], late, time(18, 0), 60)[1])

planned = [{**sessions[0], "status": "planned"}]
for message in time_agent.reminders([a], planned, datetime(2030, 1, 1, 17, 50)):
    print(message)

with tempfile.TemporaryDirectory() as folder:
    db.DB_PATH = Path(folder) / "test.db"
    db.init_db()
    sid = db.add_student("Test", "BSc")
    db.add_task(sid, "C", "2030-01-02", 50)
    time_agent.replan(sid, time(18, 0), 60, now,
                      topic_maker=lambda title, count: ['x'] * count)
    for s in db.get_sessions(sid):
        db.complete_session(s["id"])
    print("Pending tasks:", len(db.get_tasks(sid)))
