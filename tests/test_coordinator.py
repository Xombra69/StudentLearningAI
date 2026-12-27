import tempfile
from datetime import datetime
from pathlib import Path

from agents import quiz_agent, retrieval_agent
from coordinator import coordinator
from database import db

retrieval_agent.answer = lambda student_id, question, detailed=True, subject_id=None: {
    "answer": "retrieval", "sources": []}
quiz_agent.generate_quiz = lambda topic, count, student_id=None, subject_id=None: [
    f"quiz {count}"]
now = datetime(2030, 1, 1, 17, 0)


def step(sid, minutes):
    decision = coordinator.plan(sid, minutes, now, lambda topic: "notes")
    output = coordinator.run(sid, decision)
    called = output.get("answer") or output.get("quiz") or "none"
    print(decision["action"], "->", called, "| break notice:", bool(decision["break_notice"]))


with tempfile.TemporaryDirectory() as folder:
    db.DB_PATH = Path(folder) / "test.db"
    db.init_db()
    sid = db.add_student("Test", "BSc")
    step(sid, 30)
    db.add_quiz_result(sid, "Python", 1, 5, [("Q1", "a", "b")])
    step(sid, 30)
    db.add_quiz_result(sid, "Python", 2, 5, [("Q2", "a", "b")])
    step(sid, 30)
    db.add_quiz_result(sid, "Python", 5, 5)
    step(sid, 15)
    step(sid, 5)

    db.add_task(sid, "Long task", "2030-01-02", 300)
    task_id = db.get_tasks(sid)[0]["id"]
    db.replace_planned(sid, [{"task_id": task_id, "minutes": 240,
                              "start_time": "2030-01-01T10:00"}])
    db.complete_session(db.get_sessions(sid)[0]["id"])
    step(sid, 30)
