from datetime import timedelta

from database import db
from rag import retriever
from tests.helpers import on_page
from utils import clock


def page():
    from ui import progress_view
    progress_view.show()


def test_progress_page(sid, open_page, monkeypatch):
    monkeypatch.setattr(retriever, "search",
                        lambda student_id, question, top_k=3, subject_id=None: [
                            {"source": "notes.docx", "score": 0.9}])
    now = clock.now()

    def when(minutes):
        return (now + timedelta(minutes=minutes)).isoformat(timespec="minutes")

    def due(days):
        return (now.date() + timedelta(days=days)).isoformat()

    db.add_quiz_result(sid, "Social Web", 2, 5, [("Q1", "a", "b")])
    db.add_quiz_result(sid, "Social Web", 3, 5, [("Q2", "a", "b")])
    db.add_quiz_result(sid, "RDF", 5, 5)
    rdf = db.add_task(sid, "Revise RDF", due(3), 50)
    lab = db.add_task(sid, "Finish lab", due(1), 75)
    db.replace_planned(sid, [{"task_id": task, "minutes": 25, "start_time": when(m)}
                             for task, m in ((rdf, -300), (rdf, -200), (lab, -100),
                                             (lab, 120), (lab, 240))])
    for session in db.get_sessions(sid)[:2]:
        db.complete_session(session["id"])

    app = open_page(page)
    assert [(b.value, b.text) for b in app.progress] == [
        (50, "50% · 5 of 10 correct"), (100, "100% · 5 of 5 correct"),
        (0, "0 of 75 min studied · 0 of 3 sessions done"),
        (100, "50 of 50 min studied · 2 of 2 sessions done")]
    assert [e.label for e in app.expander] == [
        "Quiz scores (2)", "Quiz scores (1)", "Sessions (3)", "Sessions (2)"]
    for badge in ("Done", "Planned", "Missed"):
        assert on_page(app, f"-badge[{badge}]")
