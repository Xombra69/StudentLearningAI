import json
from datetime import timedelta

import pytest

from database import db
from rag import library
from tests.helpers import click, named, on_page, values
from ui import subjects_view
from utils import clock


def page():
    from ui import subjects_view
    subjects_view.show()


def day(days):
    return clock.today() + timedelta(days=days)


@pytest.mark.parametrize("days, badge", [
    (None, ":gray-badge[No exam date]"), (-3, ":gray-badge[Exam passed]"),
    (0, ":red-badge[Exam today]"), (5, ":red-badge[Exam in 5 days]"),
    (15, ":orange-badge[Exam in 15 days]"), (40, ":green-badge[Exam in 40 days]")])
def test_exam_badges(days, badge):
    assert subjects_view.exam_badge(None if days is None else day(days).isoformat()) == badge


def test_page_without_subjects(open_page):
    assert values(open_page(page).info) == [
        "You have no subjects yet. Create one on the Library page."]


@pytest.fixture
def subjects(sid, monkeypatch):
    graphs, cooking = db.add_subject(sid, "Graphs"), db.add_subject(sid, "Cooking")
    monkeypatch.setattr(library, "files_of", lambda student_id, subject_id: (
        [{"name": "a.txt"}] * (2 if subject_id == graphs else 0)))
    task = db.add_task(sid, "Revise graphs", day(5).isoformat(), 100, graphs)
    db.set_task_topics(task, json.dumps(["Nodes", "Edges", "Paths"]))
    soon = clock.now() + timedelta(hours=3)
    db.replace_planned_for(sid, [task], [
        {"task_id": task, "minutes": 25, "topic": "Nodes",
         "start_time": (soon - timedelta(hours=1)).isoformat(timespec="minutes")},
        {"task_id": task, "minutes": 25, "topic": "Edges",
         "start_time": soon.isoformat(timespec="minutes")}])
    db.complete_session(db.get_sessions(sid)[0]["id"])
    db.add_quiz_result(sid, "Edges", 4, 5, [], graphs)
    db.set_exam_date(graphs, day(10).isoformat())
    return graphs, cooking


def test_dashboard(open_page, subjects):
    app = open_page(page)
    assert values(app.subheader) == ["Cooking", "Graphs"]
    metrics = [(m.label, m.value) for m in app.metric]
    assert metrics[:4] == [("Files", "0"), ("Topics mastered", "0 / 0"),
                           ("Quiz average", "–"), ("Next session", "–")]
    assert metrics[4:7] == [("Files", "2"), ("Topics mastered", "1 / 3"),
                            ("Quiz average", "80%")]
    assert metrics[7][0] == "Next session" and metrics[7][1] != "–"
    assert [e.label for e in app.expander] == [
        "Plan this subject", "Exam date", "Topic mastery (3)", "Plan this subject", "Exam date"]
    assert [p.text for p in app.progress] == ["33% of your study plan mastered"]
    assert [b for b in ("Not started", "Studied", "Quizzed", "Mastered")
            if on_page(app, f"[{b}]")] == ["Not started", "Studied", "Mastered"]


def test_exam_date_is_saved_for_one_subject(sid, open_page, subjects):
    graphs, cooking = subjects

    def exams():
        return {s["id"]: s["exam_date"] for s in db.list_subjects(sid)}

    app = open_page(page)
    named(app, "date_input", f"exam-{cooking}").set_value(day(30))
    click(app, named(app, "button", f"save-{cooking}"))
    assert exams() == {graphs: day(10).isoformat(), cooking: day(30).isoformat()}
    click(app, named(app, "button", f"clear-{cooking}"))
    assert exams() == {graphs: day(10).isoformat(), cooking: None}
