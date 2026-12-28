from datetime import timedelta

from agents import notes_agent, quiz_agent
from database import db
from rag import library
from tests.helpers import button, click, values
from utils import clock

QUESTIONS = [{"question": q, "options": ["A", "B", "C", "D"], "answer": "A",
              "explanation": "Because."} for q in ("What is a node?", "What is a link?")]


def page():
    from ui import session_view
    session_view.show()


def test_studying_a_planned_session(sid, open_page, monkeypatch):
    monkeypatch.setattr(
        notes_agent, "generate_notes",
        lambda student_id, sources, topic, progress=None, subject_id=None: (
            f"## {topic}\n- key point", False))
    monkeypatch.setattr(library, "list_files",
                        lambda student_id, subject_id=None: [{"name": "notes.txt"}])
    monkeypatch.setattr(
        quiz_agent, "generate_quiz",
        lambda topic, count, student_id=None, subject_id=None: [dict(q) for q in QUESTIONS])

    soon = clock.now() + timedelta(hours=2)
    task = db.add_task(sid, "Social Web", (soon.date() + timedelta(days=3)).isoformat(), 50)
    db.replace_planned_for(sid, [task], [
        {"task_id": task, "minutes": 25, "topic": topic,
         "start_time": (soon + timedelta(minutes=wait)).isoformat(timespec="minutes")}
        for topic, wait in (("Nodes and edges", 0), ("Link types", 30))])

    app = open_page(page)
    assert len(app.selectbox[0].options) == 2
    assert [t.label for t in app.tabs] == ["📝 Notes", "🎯 Quiz"]
    assert values(app.subheader)[0] == "Nodes and edges"

    click(app, button(app, "✨ Write notes for this topic"))
    assert list(app.session_state["study_notes"].values()) == [
        "## Nodes and edges\n- key point"]
    click(app, button(app, "💾 Save to my notes"))
    assert [n["title"] for n in db.get_notes(sid)] == ["Nodes and edges"]

    click(app, button(app, "✨ Generate quiz"))
    assert len(app.radio) == 2
    app.radio[0].set_value("A")
    app.radio[1].set_value("B")
    click(app, button(app, "Submit answers"))
    assert [(h["topic"], h["score"], h["total"]) for h in db.get_quiz_history(sid)] == [
        ("Nodes and edges", 1, 2)]

    click(app, button(app, "Mark done"))
    assert [(s["topic"], s["status"]) for s in db.get_sessions(sid)] == [
        ("Nodes and edges", "done"), ("Link types", "planned")]
    assert len(app.selectbox[0].options) == 1
