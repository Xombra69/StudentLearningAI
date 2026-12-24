import tempfile
from datetime import date, timedelta
from pathlib import Path

from streamlit.testing.v1 import AppTest

from agents import topic_planner
from database import db

# Stand-in for the AI, so this test is free and instant
topic_planner.topics_for = lambda title, count, student_id, subject_id=None: [
    f"{title} topic {n}" for n in range(1, count + 1)]


def page():
    from ui import planner_view
    planner_view.show()


with tempfile.TemporaryDirectory() as folder:
    db.DB_PATH = Path(folder) / "test.db"
    db.init_db()
    sid = db.add_student("Test", "BSc")
    deadline = (date.today() + timedelta(days=5)).isoformat()
    db.add_task(sid, "Alpha", deadline, 50)
    db.add_task(sid, "Beta", deadline, 50)
    alpha = db.get_tasks(sid)[0]["id"]

    app = AppTest.from_function(page, default_timeout=30)
    app.session_state["student_id"] = sid
    app.run()
    print("Errors on open:", len(app.exception))
    print("Task choices:", len(app.multiselect[0].options), "| all selected:",
          len(app.multiselect[0].value) == 2)

    app.multiselect[0].set_value([alpha])
    next(b for b in app.button if b.label == "Build / update schedule").click()
    app.run()
    print("Errors after build:", len(app.exception))
    print("Tasks with sessions:", sorted({s["title"] for s in db.get_sessions(sid)}))
    print("Session topics:", [s["topic"] for s in db.get_sessions(sid)])
    print("Topic shown on screen:", any("Alpha topic 1" in m.value for m in app.markdown))

    app.multiselect[0].set_value([])
    next(b for b in app.button if b.label == "Build / update schedule").click()
    app.run()
    print("Warning when none chosen:", [e.value for e in app.error])
