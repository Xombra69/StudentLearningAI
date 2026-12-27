import json
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path

from streamlit.testing.v1 import AppTest

from database import db
from rag import library
from ui import subjects_view

library.files_of = lambda student_id, subject_id: [{"name": "a.txt"}] * (2 if subject_id == 1 else 0)


def page():
    from ui import subjects_view
    subjects_view.show()


print("--- Exam badges ---")
today = date.today()
for days in (None, -3, 0, 5, 15, 40):
    value = None if days is None else (today + timedelta(days=days)).isoformat()
    print(days, "->", subjects_view.exam_badge(value))

with tempfile.TemporaryDirectory() as folder:
    db.DB_PATH = Path(folder) / "test.db"
    db.init_db()
    sid = db.add_student("Test", "BSc")

    app = AppTest.from_function(page, default_timeout=30)
    app.session_state["student_id"] = sid
    app.session_state["nav_pages"] = {}
    app.run()
    print("--- No subjects ---")
    print("Errors:", len(app.exception), "|", [i.value for i in app.info])

    graphs = db.add_subject(sid, "Graphs")
    cooking = db.add_subject(sid, "Cooking")
    due = (today + timedelta(days=5)).isoformat()
    db.add_task(sid, "Revise graphs", due, 100, graphs)
    task = db.get_tasks(sid)[0]["id"]
    db.set_task_topics(task, json.dumps(["Nodes", "Edges", "Paths"]))
    soon = datetime.now() + timedelta(hours=3)
    db.replace_planned_for(sid, [task], [
        {"task_id": task, "minutes": 25, "topic": "Nodes",
         "start_time": (soon - timedelta(hours=1)).isoformat(timespec="minutes")},
        {"task_id": task, "minutes": 25, "topic": "Edges",
         "start_time": soon.isoformat(timespec="minutes")}])
    db.complete_session(db.get_sessions(sid)[0]["id"])
    db.add_quiz_result(sid, "Edges", 4, 5, [], graphs)
    db.set_exam_date(graphs, (today + timedelta(days=10)).isoformat())

    app.run()
    print("--- Dashboard ---")
    print("Errors:", len(app.exception))
    print("Cards:", [s.value for s in app.subheader])
    for number, card in enumerate(["Cooking", "Graphs"]):
        print(card, "metrics:", [
            (m.label, ("set" if m.value != "–" else "–") if m.label == "Next session" else m.value)
            for m in app.metric][number * 4:number * 4 + 4])
    print("Dropdowns:", [e.label for e in app.expander])
    print("Progress:", [p.text for p in app.progress])
    print("Badges:", sorted({b for m in app.markdown for b in
                              ("Not started", "Studied", "Quizzed", "Mastered")
                              if f"[{b}]" in m.value}))

    print("--- Exam date ---")
    box = next(d for d in app.date_input if d.key == f"exam-{cooking}")
    box.set_value(today + timedelta(days=30))
    next(b for b in app.button if b.key == f"save-{cooking}").click()
    app.run()
    print("Saved for Cooking:", [s["exam_date"] == (today + timedelta(days=30)).isoformat()
                                 for s in db.list_subjects(sid) if s["name"] == "Cooking"])
    print("Graphs date untouched:", [s["exam_date"] == (today + timedelta(days=10)).isoformat()
                                     for s in db.list_subjects(sid) if s["name"] == "Graphs"])
    next(b for b in app.button if b.key == f"clear-{cooking}").click()
    app.run()
    print("Cleared:", [(s["name"], s["exam_date"]) for s in db.list_subjects(sid)
                       if s["name"] == "Cooking"], "| errors:", len(app.exception))
