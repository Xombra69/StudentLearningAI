import tempfile
from datetime import datetime, timedelta
from pathlib import Path

from agents import performance_agent
from database import db


def names(rows):
    return [(r["topic"], r["status"], r["percent"]) for r in rows]


with tempfile.TemporaryDirectory() as folder:
    db.DB_PATH = Path(folder) / "test.db"
    db.init_db()
    sid = db.add_student("Test", "BSc")
    graphs, cooking = db.add_subject(sid, "Graphs"), db.add_subject(sid, "Cooking")
    soon = datetime.now() + timedelta(hours=3)
    due = (datetime.now().date() + timedelta(days=5)).isoformat()

    print("--- Tasks and sessions know their subject ---")
    db.add_task(sid, "Revise graphs", due, 100, graphs)
    db.add_task(sid, "Boil rice", due, 30, cooking)
    db.add_task(sid, "No subject task", due, 30)
    tasks = {t["title"]: t for t in db.get_tasks(sid)}
    print("Task subjects:", {k: v["subject_id"] for k, v in tasks.items()})
    topics = ["Nodes", "Edges", "Paths", "Cycles"]
    import json
    db.set_task_topics(tasks["Revise graphs"]["id"], json.dumps(topics))
    db.set_task_topics(tasks["Boil rice"]["id"], json.dumps(["Rice", "Water"]))
    db.replace_planned_for(sid, [tasks["Revise graphs"]["id"]], [
        {"task_id": tasks["Revise graphs"]["id"], "minutes": 25, "topic": "Nodes",
         "start_time": (soon - timedelta(hours=1)).isoformat(timespec="minutes")},
        {"task_id": tasks["Revise graphs"]["id"], "minutes": 25, "topic": "Edges",
         "start_time": soon.isoformat(timespec="minutes")},
    ])
    print("Session subject:", {s["subject_id"] for s in db.get_sessions(sid)})
    db.complete_session(db.get_sessions(sid)[0]["id"])           # "Nodes" is studied

    print("--- Topic mastery ---")
    db.add_quiz_result(sid, "Edges", 4, 5, [], graphs)
    db.add_quiz_result(sid, "paths", 1, 5, [("Q", "a", "b")], graphs)
    db.add_quiz_result(sid, "Rice", 5, 5, [], cooking)
    for row in performance_agent.mastery(sid, graphs):
        print(row["topic"], "->", row["status"], row["percent"])
    print("Cooking, task not done:", names(performance_agent.mastery(sid, cooking)))
    db.complete_task(tasks["Boil rice"]["id"])
    print("Cooking, task marked done:", names(performance_agent.mastery(sid, cooking)))

    print("--- Subject filter on analysis ---")
    print("All subjects:", [t["topic"] for t in performance_agent.analyse(sid)["topics"]])
    print("Graphs only:", [t["topic"] for t in performance_agent.analyse(sid, graphs)["topics"]])
    print("Cooking only:", [t["topic"] for t in performance_agent.analyse(sid, cooking)["topics"]])
    print("Mistakes of Cooking:", performance_agent.analyse(sid, cooking)["revise"])

    print("--- Dashboard numbers ---")
    info = performance_agent.subject_summary(sid, graphs)
    print("Graphs:", info["mastered"], "of", info["total"], "mastered | quiz average:",
          info["quiz_average"], "| quizzes:", info["quizzes"],
          "| pending tasks:", info["pending_tasks"], "| next session:",
          info["next_session"] == soon.isoformat(timespec="minutes"))
    empty = performance_agent.subject_summary(sid, db.add_subject(sid, "Empty"))
    print("Empty subject:", empty["total"], empty["quiz_average"], empty["next_session"])

    print("--- Exam dates ---")
    db.set_exam_date(graphs, "2031-05-01")
    def exam_of(subject_id):
        return next(s["exam_date"] for s in db.list_subjects(sid) if s["id"] == subject_id)

    print("Set:", exam_of(graphs))
    db.set_exam_date(graphs, None)
    print("Cleared:", exam_of(graphs))

    print("--- Deleting a subject keeps your history ---")
    db.delete_subject(graphs)
    print("Task kept without subject:",
          [t["subject_id"] for t in db.get_tasks(sid) if t["title"] == "Revise graphs"])
    print("Quiz history kept:", sorted((q["topic"], q["subject_id"])
                                       for q in db.get_quiz_history(sid)))
