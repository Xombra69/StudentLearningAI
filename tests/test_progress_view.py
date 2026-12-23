import tempfile
from datetime import datetime, timedelta
from pathlib import Path

from streamlit.testing.v1 import AppTest

from database import db
from rag import retriever

retriever.INDEX_PATH = Path(__file__)       # pretend the search index exists
retriever.search = lambda question, top_k=3: [{"source": "notes.docx", "score": 0.9}]


def page():
    from ui import progress_view
    progress_view.show()


now = datetime.now()


def when(minutes):
    return (now + timedelta(minutes=minutes)).isoformat(timespec="minutes")


with tempfile.TemporaryDirectory() as folder:
    db.DB_PATH = Path(folder) / "test.db"
    db.init_db()
    sid = db.add_student("Test", "BSc")
    db.add_quiz_result(sid, "Social Web", 2, 5, [("Q1", "a", "b")])
    db.add_quiz_result(sid, "Social Web", 3, 5, [("Q2", "a", "b")])
    db.add_quiz_result(sid, "RDF", 5, 5)

    due = lambda days: (now.date() + timedelta(days=days)).isoformat()
    db.add_task(sid, "Revise RDF", due(3), 50)
    db.add_task(sid, "Finish lab", due(1), 75)
    rdf, lab = [t["id"] for t in db.get_tasks(sid)]
    db.replace_planned(sid, [
        {"task_id": rdf, "minutes": 25, "start_time": when(-300)},
        {"task_id": rdf, "minutes": 25, "start_time": when(-200)},
        {"task_id": lab, "minutes": 25, "start_time": when(-100)},
        {"task_id": lab, "minutes": 25, "start_time": when(120)},
        {"task_id": lab, "minutes": 25, "start_time": when(240)},
    ])
    for session in db.get_sessions(sid)[:2]:
        db.complete_session(session["id"])

    app = AppTest.from_function(page, default_timeout=30)
    app.session_state["student_id"] = sid
    app.run()

    print("Errors:", len(app.exception))
    for error in app.exception:
        print(error.value)
    print("Progress bars:")
    for bar in app.progress:
        print(" -", bar.value, "|", getattr(bar, "text", ""))
    print("Dropdowns:", [e.label for e in app.expander])
    print("Badges seen:", sorted({b for m in app.markdown for b in
                                  ("Done", "Planned", "Missed") if f"-badge[{b}]" in m.value}))