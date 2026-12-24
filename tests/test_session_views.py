import json
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

from streamlit.testing.v1 import AppTest

from agents import notes_agent, quiz_agent
from database import db
from ui import session_view

# Stand-ins for the AI, so this test is free and instant
notes_agent.generate_notes = lambda files, topic, progress=None: (f"## {topic}\n- key point", False)
QUESTIONS = [
    {"question": "What is a node?", "options": ["A", "B", "C", "D"],
     "answer": "A", "explanation": "Because."},
    {"question": "What is a link?", "options": ["A", "B", "C", "D"],
     "answer": "A", "explanation": "Because."},
]
quiz_agent.generate_quiz = lambda topic, count, student_id=None: [dict(q) for q in QUESTIONS]


def page():
    from ui import session_view
    session_view.show()


def button(app, label):
    return next(b for b in app.button if b.label == label)


with tempfile.TemporaryDirectory() as folder:
    library = Path(folder) / "library"
    library.mkdir()
    (library / "notes.txt").write_text("Some notes", encoding="utf-8")
    session_view.KNOWLEDGE_DIR = library

    db.DB_PATH = Path(folder) / "test.db"
    db.init_db()
    sid = db.add_student("Test", "BSc")
    due = (datetime.now().date() + timedelta(days=3)).isoformat()
    db.add_task(sid, "Social Web", due, 50)
    task = db.get_tasks(sid)[0]["id"]
    soon = datetime.now() + timedelta(hours=2)
    db.replace_planned_for(sid, [task], [
        {"task_id": task, "minutes": 25, "topic": "Nodes and edges",
         "start_time": soon.isoformat(timespec="minutes")},
        {"task_id": task, "minutes": 25, "topic": "Link types",
         "start_time": (soon + timedelta(minutes=30)).isoformat(timespec="minutes")},
    ])

    app = AppTest.from_function(page, default_timeout=30)
    app.session_state["student_id"] = sid
    app.run()
    print("Errors on open:", len(app.exception))
    print("Sessions to choose from:", len(app.selectbox[0].options))
    print("Tabs:", [t.label for t in app.tabs])
    print("Session shown:", [s.value for s in app.subheader][0])

    button(app, "✨ Write notes for this topic").click()
    app.run()
    print("Errors after notes:", len(app.exception))
    print("Notes written:", list(app.session_state["study_notes"].values()))
    button(app, "💾 Save to my notes").click()
    app.run()
    print("Saved in Notes page:", [n["title"] for n in db.get_notes(sid)])

    button(app, "✨ Generate quiz").click()
    app.run()
    print("Questions shown:", len(app.radio))
    app.radio[0].set_value("A")
    app.radio[1].set_value("B")
    button(app, "Submit answers").click()
    app.run()
    print("Errors after quiz:", len(app.exception))
    print("Quiz saved:", [(h["topic"], h["score"], h["total"]) for h in db.get_quiz_history(sid)])

    button(app, "Mark done").click()
    app.run()
    statuses = [(s["topic"], s["status"]) for s in db.get_sessions(sid)]
    print("Sessions now:", statuses)
    print("Left to choose from:", len(app.selectbox[0].options))
    print("Errors at end:", len(app.exception))