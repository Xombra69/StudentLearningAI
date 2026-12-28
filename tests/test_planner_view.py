from datetime import datetime, timedelta

import pytest

from agents import topic_planner
from database import db
from tests.helpers import button, click, labelled, on_page, values
from utils import clock


def page():
    from ui import planner_view
    planner_view.show()


@pytest.fixture(autouse=True)
def asked(monkeypatch):
    """Stand-in for the AI. Remembers which topics were asked for."""
    asked = []

    def topics(title, count, student_id, subject_id=None):
        asked.append((title, subject_id))
        return [f"{title} topic {n}" for n in range(1, count + 1)]

    monkeypatch.setattr(topic_planner, "topics_for", topics)
    return asked


def due(days):
    return clock.today() + timedelta(days=days)


def test_scheduling_only_the_chosen_tasks(sid, open_page):
    alpha = db.add_task(sid, "Alpha", due(5).isoformat(), 50)
    db.add_task(sid, "Beta", due(5).isoformat(), 50)
    app = open_page(page)
    assert len(app.multiselect[0].options) == len(app.multiselect[0].value) == 2

    app.multiselect[0].set_value([alpha])
    click(app, button(app, "Build / update schedule"))
    assert [(s["title"], s["topic"]) for s in db.get_sessions(sid)] == [
        ("Alpha", "Alpha topic 1"), ("Alpha", "Alpha topic 2")]
    assert on_page(app, "Alpha topic 1")

    app.multiselect[0].set_value([])
    click(app, button(app, "Build / update schedule"))
    assert values(app.error) == ["Choose at least one task to schedule."]


def test_task_with_a_subject(sid, open_page, asked):
    graphs = db.add_subject(sid, "Graphs")
    app = open_page(page)
    subject = labelled(app, "selectbox", "Subject")
    assert subject.options == ["No subject", "Graphs"]

    app.text_input[0].set_value("Revise graphs")
    subject.select_index(1)
    labelled(app, "date_input", "Deadline").set_value(due(5))
    click(app, button(app, "Add task"))
    task = db.get_tasks(sid)[0]
    assert (task["title"], task["subject_id"]) == ("Revise graphs", graphs)
    assert on_page(app, "blue-badge[Graphs]")
    assert app.multiselect[0].options == ["Revise graphs (Graphs)"]

    click(app, button(app, "Build / update schedule"))
    assert asked == [("Revise graphs", graphs)]
    assert {s["subject_id"] for s in db.get_sessions(sid)} == {graphs}


def test_finishing_a_future_session_counts_today(sid, open_page):
    task = db.add_task(sid, "Alpha", due(9).isoformat(), 50)
    later = datetime.combine(due(4), datetime.min.time()).replace(hour=18)
    db.replace_planned_for(sid, [task], [
        {"task_id": task, "minutes": 25, "topic": "T",
         "start_time": later.isoformat(timespec="minutes")}])
    app = open_page(page)
    assert app.progress[0].text == "Today: 0 of 120 minutes studied"
    click(app, button(app, "Mark done"))
    assert app.progress[0].text == "Today: 25 of 120 minutes studied"
