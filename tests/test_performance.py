import tempfile
from pathlib import Path

from agents import performance_agent
from database import db

with tempfile.TemporaryDirectory() as folder:
    db.DB_PATH = Path(folder) / "test.db"
    db.init_db()
    sid = db.add_student("Test", "BSc")
    db.add_quiz_result(sid, "Python", 1, 5, [("Q1", "a", "b")])
    db.add_quiz_result(sid, "python", 2, 5, [("Q2", "a", "b")])
    db.add_quiz_result(sid, "DBMS", 5, 5)

    result = performance_agent.analyse(sid)
    for t in result["topics"]:
        print(t["topic"].lower(), t["percent"], t["level"])
    print("Recurring:", len(result["recurring"]))
    print("Revise:", sorted(result["revise"]))