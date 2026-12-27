import tempfile
from datetime import date, timedelta
from pathlib import Path

from streamlit.testing.v1 import AppTest

from agents import subject_planner
from database import db
from rag import library

subject_planner.syllabus_for = lambda student_id, subject, count: ["Nodes", "Edges", "Paths"][:count]
library.files_of = lambda student_id, subject_id: [] if subject_id == 2 else [{"name": "a.txt"}]


def page():
    from ui import subjects_view
    subjects_view.show()


def named(app, kind, key):
    return next(w for w in getattr(app, kind) if w.key == key)


today = date.today()
with tempfile.TemporaryDirectory() as folder:
    db.DB_PATH = Path(folder) / "test.db"
    db.init_db()
    sid = db.add_student("Test", "BSc")
    graphs, empty = db.add_subject(sid, "Graphs"), db.add_subject(sid, "Library")
    # subjects are listed alphabetically: Graphs is first

    app = AppTest.from_function(page, default_timeout=30)
    app.session_state["student_id"] = sid
    app.session_state["nav_pages"] = {}
    app.run()
    print("Errors on open:", len(app.exception))
    print("Dropdowns:", [e.label for e in app.expander][:3])
    print("Subject without files:", [i.value for i in app.info])

    named(app, "button", f"plan-suggest-{graphs}").click()
    app.run()
    print("Suggested topics:", named(app, "text_area", f"plan-topics-{graphs}").value.split("\n"))

    print("--- Mistakes are explained ---")
    named(app, "button", f"plan-create-{graphs}").click()
    app.run()
    print("Without an exam date:", [e.value for e in app.error])
    named(app, "date_input", f"plan-exam-{graphs}").set_value(today + timedelta(days=1))
    named(app, "button", f"plan-create-{graphs}").click()
    app.run()
    print("Exam too soon:", [e.value for e in app.error])

    print("--- Creating the plan ---")
    named(app, "date_input", f"plan-exam-{graphs}").set_value(today + timedelta(days=30))
    named(app, "text_area", f"plan-topics-{graphs}").set_value("Nodes\nEdges\n\n  ")
    named(app, "button", f"plan-create-{graphs}").click()
    app.run()
    print("Errors:", len(app.exception))
    print("Message:", [s.value for s in app.success])
    print("Tasks made:", sorted(t["title"] for t in db.get_all_tasks(sid)))
    print("Exam saved:", db.list_subjects(sid)[0]["exam_date"] == (today + timedelta(days=30)).isoformat())
    print("Sessions planned:", len(db.get_sessions(sid)) > 0)
    print("Topics wait for the next suggestion:", f"plan-topics-{graphs}" not in app.session_state)
    print("Topic mastery now lists:", [e.label for e in app.expander if "Topic mastery" in e.label])

    print("--- Planning again replaces the plan ---")
    named(app, "button", f"plan-suggest-{graphs}").click()
    app.run()
    named(app, "button", f"plan-create-{graphs}").click()
    app.run()
    print("Message:", [s.value for s in app.success],
          [i.value for i in app.info if i.value.startswith("Replaced")])
    print("Tasks after replanning:", len(db.get_all_tasks(sid)), "| errors:", len(app.exception))
