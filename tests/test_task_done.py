import tempfile
from pathlib import Path

from database import db

with tempfile.TemporaryDirectory() as folder:
    db.DB_PATH = Path(folder) / "test.db"
    db.init_db()
    sid = db.add_student("Test", "BSc")
    db.add_task(sid, "Old task", "2020-01-01", 30)
    task_id = db.get_tasks(sid)[0]["id"]
    db.replace_planned(sid, [{"task_id": task_id, "minutes": 25,
                              "start_time": "2030-01-01T18:00"}])
    print("Before:", len(db.get_tasks(sid)), "task,", len(db.get_sessions(sid)), "session")
    db.complete_task(task_id)
    print("After:", len(db.get_tasks(sid)), "task,", len(db.get_sessions(sid)), "session")