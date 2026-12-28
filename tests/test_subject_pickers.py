import pytest

from agents import notes_agent, quiz_agent, retrieval_agent
from database import db
from rag import library
from tests.helpers import button, click


def chat():
    from ui import chat_view
    chat_view.show()


def quiz():
    from ui import quiz_view
    quiz_view.show()


def notes():
    from ui import notes_view
    notes_view.show()


@pytest.fixture
def calls(sid, monkeypatch):
    seen = {"graphs": db.add_subject(sid, "Graphs"), "cooking": db.add_subject(sid, "Cooking")}
    files = {seen["graphs"]: [{"name": "graphs.txt"}],
             seen["cooking"]: [{"name": "cooking.txt"}, {"name": "rice.txt"}]}
    monkeypatch.setattr(
        retrieval_agent, "answer",
        lambda student_id, question, detailed=True, subject_id=None: (
            seen.update(chat=subject_id) or {"answer": "Reply.", "sources": []}))
    monkeypatch.setattr(
        quiz_agent, "generate_quiz",
        lambda topic, count, student_id, subject_id=None: seen.update(quiz=subject_id) or [])
    monkeypatch.setattr(
        notes_agent, "generate_notes",
        lambda student_id, sources, topic="", progress=None, subject_id=None: (
            seen.update(notes=(sources, subject_id)) or ("## Notes", False)))
    monkeypatch.setattr(
        library, "list_files", lambda student_id, subject_id=None: (
            files.get(subject_id) or [f for group in files.values() for f in group]))
    return seen


CHOICES = ["All subjects", "Cooking", "Graphs"]


def test_chat_uses_the_chosen_subject(open_page, calls):
    app = open_page(chat)
    assert app.selectbox[0].options == CHOICES
    app.chat_input[0].set_value("What is a node?").run()
    assert calls["chat"] is None
    app.selectbox[0].select_index(1).run()
    app.chat_input[0].set_value("How to boil rice?").run()
    assert calls["chat"] == calls["cooking"]
    assert not app.exception


def test_quiz_uses_the_chosen_subject(open_page, calls):
    app = open_page(quiz)
    assert app.selectbox[0].options == CHOICES
    app.selectbox[0].select_index(2)
    app.text_input[0].set_value("Nodes")
    click(app, button(app, "✨ Generate quiz"))
    assert calls["quiz"] == calls["graphs"]


def test_notes_use_the_chosen_subject(open_page, calls):
    app = open_page(notes)
    assert app.selectbox[0].options == CHOICES
    assert app.multiselect[0].options == ["cooking.txt", "graphs.txt", "rice.txt"]
    app.selectbox[0].select_index(1).run()
    assert app.multiselect[0].options == ["cooking.txt", "rice.txt"]
    app.multiselect[0].set_value(["rice.txt"])
    app.text_input[0].set_value("Boiling")
    click(app, button(app, "✨ Generate notes"))
    assert calls["notes"] == (["rice.txt"], calls["cooking"])


def test_notes_opened_from_the_progress_page(open_page, calls):
    open_page(notes, notes_subject=calls["cooking"], notes_prefill="Nodes")
    assert calls["notes"] == (["cooking.txt", "graphs.txt", "rice.txt"], None)
