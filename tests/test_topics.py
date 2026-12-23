import json
import tempfile
from datetime import datetime, time, timedelta
from pathlib import Path

from agents import time_agent, topic_planner
from database import db

print("--- Topic planner ---")
topic_planner.retriever.INDEX_PATH = Path(__file__)
topic_planner.retriever.search = lambda question, top_k=3: [{"text": "notes"}]


def ai_says(reply):
    def fake(prompt, timeout=30):
        if isinstance(reply, Exception):
            raise reply
        return reply
    topic_planner.ask_llm = fake


ai_says('["Nodes and edges", "Link types", "Communities"]')
print("Normal:", topic_planner.topics_for("Social Web", 3))
ai_says('["Only one"]')
print("Too few:", topic_planner.topics_for("Social Web", 3))
ai_says("[]")
print("Not covered:", topic_planner.topics_for("Social Web", 2))
ai_says(RuntimeError("AI is down"))
print("AI down:", topic_planner.topics_for("Social Web", 2))
print("One session:", topic_planner.topics_for("Social Web", 1))

print("--- Choosing tasks ---")
calls = []


def maker(title, count):
    calls.append(title)
    return [f"{title} topic {n}" for n in range(1, count + 1)]


now = datetime(2030, 1, 1, 9, 0)
with tempfile.TemporaryDirectory() as folder:
    db.DB_PATH = Path(folder) / "test.db"
    db.init_db()
    sid = db.add_student("Test", "BSc")
    db.add_task(sid, "Alpha", "2030-01-03", 75)
    db.add_task(sid, "Beta", "2030-01-03", 50)
    alpha, beta = [t["id"] for t in db.get_tasks(sid)]

    time_agent.replan(sid, time(10, 0), 120, now, {beta}, maker)
    print("Only Beta planned:", {s["title"] for s in db.get_sessions(sid)})
    beta_before = [(s["start_time"], s["topic"]) for s in db.get_sessions(sid)]

    time_agent.replan(sid, time(10, 0), 120, now, {alpha}, maker)
    sessions = db.get_sessions(sid)
    print("Both planned:", sorted({s["title"] for s in sessions}))
    print("Beta untouched:", beta_before ==
          [(s["start_time"], s["topic"]) for s in sessions if s["task_id"] == beta])

    ordered = sorted(sessions, key=lambda s: s["start_time"])
    clash = any(datetime.fromisoformat(nxt["start_time"]) <
                datetime.fromisoformat(cur["start_time"]) + timedelta(minutes=cur["minutes"])
                for cur, nxt in zip(ordered, ordered[1:]))
    print("Sessions overlap:", clash)
    print("Alpha topics:", [s["topic"] for s in sessions if s["task_id"] == alpha])

    print("--- Topics continue after progress ---")
    first = [s for s in db.get_sessions(sid) if s["task_id"] == alpha][0]
    db.complete_session(first["id"])
    calls.clear()
    time_agent.replan(sid, time(10, 0), 120, now, {alpha}, maker)
    print("Alpha topics now:", [(s["topic"], s["status"]) for s in db.get_sessions(sid)
                                if s["task_id"] == alpha])
    print("AI asked again:", bool(calls))
    print("Topics saved on task:", json.loads(
        [t for t in db.get_all_tasks(sid) if t["id"] == alpha][0]["topics"]))