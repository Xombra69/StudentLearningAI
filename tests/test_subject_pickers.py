import tempfile
from pathlib import Path

from streamlit.testing.v1 import AppTest

from agents import notes_agent, quiz_agent, retrieval_agent
from database import db
from rag import library

calls = {}
retrieval_agent.answer = lambda student_id, question, detailed=True, subject_id=None: (
    calls.update(chat=subject_id) or {"answer": "Reply.", "sources": []})
quiz_agent.generate_quiz = lambda topic, count, student_id, subject_id=None: (
    calls.update(quiz=subject_id) or [])
notes_agent.generate_notes = lambda student_id, sources, topic="", progress=None, subject_id=None: (
    calls.update(notes=(sources, subject_id)) or ("## Notes", False))

FILES = {1: [{"name": "graphs.txt"}], 2: [{"name": "cooking.txt"}, {"name": "rice.txt"}]}
library.list_files = lambda student_id, subject_id=None: (
    FILES.get(subject_id) or [f for files in FILES.values() for f in files])


def chat():
    from ui import chat_view
    chat_view.show()


def quiz():
    from ui import quiz_view
    quiz_view.show()


def notes():
    from ui import notes_view
    notes_view.show()


def start(page, sid):
    app = AppTest.from_function(page, default_timeout=30)
    app.session_state["student_id"] = sid
    app.session_state["nav_pages"] = {}
    app.run()
    return app


with tempfile.TemporaryDirectory() as folder:
    db.DB_PATH = Path(folder) / "test.db"
    db.init_db()
    sid = db.add_student("Test", "BSc")
    graphs, cooking = db.add_subject(sid, "Graphs"), db.add_subject(sid, "Cooking")
    print("Graphs is subject", graphs, "and Cooking is subject", cooking)

    print("--- Chat ---")
    app = start(chat, sid)
    print("Errors:", len(app.exception), "| choices:", app.selectbox[0].options)
    app.chat_input[0].set_value("What is a node?").run()
    print("All subjects sends:", calls["chat"])
    app.selectbox[0].select_index(1).run()      # Cooking
    app.chat_input[0].set_value("How to boil rice?").run()
    print("Cooking sends:", calls["chat"], "| errors:", len(app.exception))

    print("--- Quiz ---")
    app = start(quiz, sid)
    print("Errors:", len(app.exception), "| choices:", app.selectbox[0].options)
    app.selectbox[0].select_index(2)      # Graphs
    app.text_input[0].set_value("Nodes")
    next(b for b in app.button if b.label == "✨ Generate quiz").click()
    app.run()
    print("Graphs sends:", calls["quiz"], "| errors:", len(app.exception))

    print("--- Notes ---")
    app = start(notes, sid)
    print("Errors:", len(app.exception), "| subjects:", app.selectbox[0].options)
    print("All files:", app.multiselect[0].options)
    app.selectbox[0].select_index(1).run()      # Cooking
    print("Cooking files:", app.multiselect[0].options)
    app.multiselect[0].set_value(["rice.txt"])
    app.text_input[0].set_value("Boiling")
    next(b for b in app.button if b.label == "✨ Generate notes").click()
    app.run()
    print("Notes call:", calls["notes"], "| errors:", len(app.exception))

    app = AppTest.from_function(notes, default_timeout=30)
    app.session_state["student_id"] = sid
    app.session_state["nav_pages"] = {}
    app.session_state["notes_subject"] = cooking
    app.session_state["notes_prefill"] = "Nodes"
    app.run()
    print("From Progress page:", calls["notes"], "| errors:", len(app.exception))
