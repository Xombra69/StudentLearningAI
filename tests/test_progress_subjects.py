import tempfile
from pathlib import Path

from streamlit.testing.v1 import AppTest

from database import db
from rag import retriever

searched = []
retriever.search = lambda student_id, question, top_k=3, subject_id=None: (
    searched.append(subject_id) or [{"source": "notes.docx", "score": 0.9}])


def page():
    from ui import progress_view
    progress_view.show()


def bars(app):
    return [b.text for b in app.progress]


with tempfile.TemporaryDirectory() as folder:
    db.DB_PATH = Path(folder) / "test.db"
    db.init_db()
    sid = db.add_student("Test", "BSc")
    graphs, cooking = db.add_subject(sid, "Graphs"), db.add_subject(sid, "Cooking")
    db.add_quiz_result(sid, "Nodes", 2, 5, [("Q1", "a", "b")], graphs)
    db.add_quiz_result(sid, "Nodes", 3, 5, [("Q2", "a", "b")], graphs)
    db.add_quiz_result(sid, "Rice", 5, 5, [], cooking)
    db.add_task(sid, "Revise graphs", "2031-01-01", 50, graphs)
    db.add_task(sid, "Boil rice", "2031-01-01", 25, cooking)

    app = AppTest.from_function(page, default_timeout=30)
    app.session_state["student_id"] = sid
    app.run()
    print("Errors:", len(app.exception), "| choices:", app.selectbox[0].options)
    print("All subjects:", [b for b in bars(app) if "correct" in b])
    print("Tasks shown:", sorted(t for t in ("Revise graphs", "Boil rice")
                                 if any(t in m.value for m in app.markdown)))

    app.selectbox[0].select_index(2).run()       # Graphs
    print("Graphs:", [b for b in bars(app) if "correct" in b], "| errors:", len(app.exception))
    print("Tasks shown:", sorted(t for t in ("Revise graphs", "Boil rice")
                                 if any(t in m.value for m in app.markdown)))
    print("Next step searches inside subject:", searched[-1] == graphs)
    print("Recurring warning:", [w.value for w in app.warning])

    app.selectbox[0].select_index(1).run()       # Cooking
    print("Cooking:", [b for b in bars(app) if "correct" in b], "| errors:", len(app.exception))
    print("Recurring warning:", [w.value for w in app.warning])
