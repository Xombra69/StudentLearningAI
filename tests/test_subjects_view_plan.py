from datetime import timedelta

from agents import subject_planner
from database import db
from rag import library
from tests.helpers import click, named, values
from utils import clock


def page():
    from ui import subjects_view
    subjects_view.show()


def test_planning_a_subject_from_its_card(sid, open_page, monkeypatch):
    graphs, empty = db.add_subject(sid, "Graphs"), db.add_subject(sid, "Library")
    monkeypatch.setattr(subject_planner, "syllabus_for",
                        lambda student_id, subject, count: ["Nodes", "Edges", "Paths"][:count])
    monkeypatch.setattr(library, "files_of", lambda student_id, subject_id: (
        [] if subject_id == empty else [{"name": "a.txt"}]))
    exam = clock.today() + timedelta(days=30)

    def press(name):
        click(app, named(app, "button", f"plan-{name}-{graphs}"))

    app = open_page(page)
    assert values(app.info) == [
        "Add study material to this subject on the Library page first."]
    press("suggest")
    assert named(app, "text_area", f"plan-topics-{graphs}").value == "Nodes\nEdges\nPaths"

    press("create")
    assert values(app.error) == ["Choose your exam date first."]
    named(app, "date_input", f"plan-exam-{graphs}").set_value(exam)
    named(app, "text_area", f"plan-topics-{graphs}").set_value("Nodes\nEdges\n\n  ")
    press("create")
    assert values(app.success) == [
        "Plan created: 3 tasks and 6 sessions. See them on the Planner page."]
    assert sorted(t["title"] for t in db.get_all_tasks(sid)) == [
        "Graphs: Edges", "Graphs: Nodes", "Graphs: revision"]
    assert db.list_subjects(sid)[0]["exam_date"] == exam.isoformat()
    assert len(db.get_sessions(sid)) == 6
    assert f"plan-topics-{graphs}" not in app.session_state
    assert "Topic mastery (2)" in [e.label for e in app.expander]

    press("suggest")
    press("create")
    assert values(app.success) == [
        "Plan created: 4 tasks and 8 sessions. See them on the Planner page."]
    assert "Replaced 3 tasks from your earlier plan." in values(app.info)
    assert len(db.get_all_tasks(sid)) == 4
