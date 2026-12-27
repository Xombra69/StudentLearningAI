import tempfile
from datetime import date, timedelta
from pathlib import Path

from streamlit.testing.v1 import AppTest

from agents import topic_planner
from database import db

asked = []


def fake_topics(title, count, student_id, subject_id=None):
    asked.append((title, subject_id))
    return [f"{title} topic {n}" for n in range(1, count + 1)]


topic_planner.topics_for = fake_topics


def page():
    from ui import planner_view
    planner_view.show()


with tempfile.TemporaryDirectory() as folder:
    db.DB_PATH = Path(folder) / "test.db"
    db.init_db()
    sid = db.add_student("Test", "BSc")
    graphs = db.add_subject(sid, "Graphs")

    app = AppTest.from_function(page, default_timeout=30)
    app.session_state["student_id"] = sid
    app.session_state["nav_pages"] = {}
    app.run()
    print("Errors on open:", len(app.exception))
    form_subject = next(s for s in app.selectbox if s.label == "Subject")
    print("Subject choices:", form_subject.options)

    app.text_input[0].set_value("Revise graphs")
    form_subject.select_index(1)
    next(d for d in app.date_input if d.label == "Deadline").set_value(
        date.today() + timedelta(days=5))
    next(b for b in app.button if b.label == "Add task").click()
    app.run()
    task = db.get_tasks(sid)[0]
    print("Task saved with subject:", task["title"], task["subject_id"] == graphs)
    print("Shown with subject badge:", any("blue-badge[Graphs]" in m.value
                                           for m in app.markdown))
    print("Choice label:", app.multiselect[0].options)

    next(b for b in app.button if b.label == "Build / update schedule").click()
    app.run()
    print("Topics were planned inside the subject:", asked == [("Revise graphs", graphs)])
    print("Sessions carry the subject:", {s["subject_id"] == graphs for s in db.get_sessions(sid)})
    print("Session rows show it:", any("blue-badge[Graphs]" in m.value for m in app.markdown))
    print("Errors at end:", len(app.exception))
