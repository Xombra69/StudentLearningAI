import json
import tempfile
from datetime import date, datetime, time, timedelta
from pathlib import Path

from agents import subject_planner, time_agent
from database import db

today = date(2030, 1, 1)

print("--- Plan maths ---")
specs, stats = subject_planner.plan_specs(
    "Graphs", ["Nodes", "Edges", "Paths", "Cycles"], date(2030, 1, 31), today, 50, 120)
for spec in specs:
    print(f"{spec['title']:<18} {spec['start_date']} -> {spec['deadline']}  "
          f"{spec['minutes']} min  {spec['topics']}")
print("Stats:", stats)
try:
    subject_planner.plan_specs("Graphs", ["A"], date(2030, 1, 3), today, 50, 120)
except ValueError as error:
    print("Exam too soon:", error)
tight, tight_stats = subject_planner.plan_specs(
    "Graphs", list("ABCDEFGH"), date(2030, 1, 6), today, 100, 120)
print("8 topics in 5 days:", [s["deadline"][-2:] for s in tight[:-1]],
      "| needs", tight_stats["total"], "of", tight_stats["capacity"], "minutes")

print("--- Syllabus from the notes ---")
subject_planner.retriever.search = lambda student_id, question, top_k=3, subject_id=None: (
    [{"text": "notes"}] if subject_id == 1 else [])
replies = iter(['["Nodes", "Edges", "nodes", "Paths", "Cycles", "Trees"]',
                'Sure! ["Only one"] Hope that helps.'])
subject_planner.ask_llm = lambda prompt, timeout=30: next(replies)
subject = {"id": 1, "name": "Graphs", "exam_date": None}
print("Deduplicated and limited:", subject_planner.syllabus_for(1, subject, 4))
print("Extra words around the list:", subject_planner.syllabus_for(1, subject, 4))
try:
    subject_planner.syllabus_for(1, {"id": 2, "name": "Empty"}, 4)
except ValueError as error:
    print("No notes:", error)

print("--- Scheduler respects start dates ---")
now = datetime(2030, 1, 1, 9, 0)
task = {"id": 1, "title": "T", "deadline": "2030-01-10", "remaining": 50,
        "start_date": "2030-01-05"}
sessions, _ = time_agent.build_schedule([task], now, time(18, 0), 120)
print("First session:", sessions[0]["start_time"])
task["start_date"] = None
print("Without a start date:", time_agent.build_schedule([task], now, time(18, 0), 120)[0][0]["start_time"])

print("--- Creating a plan ---")
with tempfile.TemporaryDirectory() as folder:
    db.DB_PATH = Path(folder) / "test.db"
    db.init_db()
    sid = db.add_student("Test", "BSc")
    graphs = db.add_subject(sid, "Graphs")
    subject = db.list_subjects(sid)[0]
    exam = date(2030, 2, 10)
    result = subject_planner.create_plan(
        sid, subject, ["Nodes", "Edges", "Paths", "Cycles"], exam, 50, time(18, 0), 120, now)
    print("Created:", {k: result[k] for k in ("tasks", "sessions", "removed", "skipped")},
          "| unscheduled:", result["unscheduled"])
    print("Exam date saved:", db.list_subjects(sid)[0]["exam_date"])
    tasks = {t["title"]: t for t in db.get_all_tasks(sid)}
    print("Sources:", sorted((t["title"].split(": ")[1], t["source"]) for t in tasks.values()))
    sessions = db.get_sessions(sid)
    inside = all(task["start_date"] <= s["start_time"][:10] <= task["deadline"]
                 for s in sessions for task in tasks.values() if task["id"] == s["task_id"])
    print("Every session inside its window:", inside)
    print("Revision is last:", max(sessions, key=lambda s: s["start_time"])["title"])
    print("Session topics of Nodes:", [s["topic"] for s in sessions if s["title"].endswith("Nodes")])
    print("Revision topics:", [s["topic"] for s in sessions if s["title"].endswith("revision")])

    print("--- Planning again keeps your progress ---")
    first = next(s for s in db.get_sessions(sid) if s["title"].endswith("Nodes"))
    db.complete_session(first["id"])
    again = subject_planner.create_plan(
        sid, subject, ["Nodes", "Edges", "Paths", "Cycles", "Trees"], exam, 50,
        time(18, 0), 120, now)
    print("Replaced:", again["removed"], "| kept as is:", again["skipped"],
          "| new tasks:", again["tasks"])
    titles = sorted(t["title"].split(": ")[1] for t in db.get_all_tasks(sid))
    print("Tasks now:", titles)
    print("Done session survived:",
          [(s["topic"], s["status"]) for s in db.get_sessions(sid) if s["status"] == "done"])
    try:
        subject_planner.create_plan(sid, subject, ["Nodes"], exam, 50, time(18, 0), 120, now)
    except ValueError as error:
        print("Nothing new:", error)
    try:
        subject_planner.create_plan(sid, subject, ["  "], exam, 50, time(18, 0), 120, now)
    except ValueError as error:
        print("Empty list:", error)

    print("--- An impossible plan is flagged ---")
    other = db.add_subject(sid, "Heavy")
    heavy = next(s for s in db.list_subjects(sid) if s["name"] == "Heavy")
    crowded = subject_planner.create_plan(
        sid, heavy, list("ABCDEF"), date(2030, 1, 5), 100, time(18, 0), 120, now)
    print("Needs more than it can fit:", crowded["total"] > crowded["capacity"],
          "| some minutes do not fit:", bool(crowded["unscheduled"]))
