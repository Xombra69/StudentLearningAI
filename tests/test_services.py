"""The rules behind the pages, tested without any page."""
import subprocess
import sys
from datetime import date, datetime, time, timedelta

import pytest

from agents import retrieval_agent
from config import BASE_DIR
from database import db
from rag import library
from services import (chat, material, planner, profiles, progress, quizzes, subjects)

NOW = datetime(2030, 1, 5, 17, 0)
TODAY = NOW.date()


def test_nothing_behind_the_pages_needs_streamlit():
    code = (
        "import importlib, pathlib, sys\n"
        "for folder in ('agents', 'coordinator', 'database', 'rag', 'services', 'utils'):\n"
        "    for path in pathlib.Path(folder).glob('*.py'):\n"
        "        importlib.import_module(f'{folder}.{path.stem}')\n"
        "assert 'streamlit' not in sys.modules\n")
    done = subprocess.run([sys.executable, "-c", code], cwd=BASE_DIR,
                          capture_output=True, text=True)
    assert done.returncode == 0, done.stderr


def test_profiles():
    sid = profiles.create("  Asha ", " BSc ", "owl")
    student = db.get_student(sid)
    assert (student["name"], student["course"], student["avatar"]) == ("Asha", "BSc", "owl")
    for name, course in (("", "BSc"), ("Asha", "  ")):
        with pytest.raises(ValueError, match="both name and course"):
            profiles.create(name, course, "fox")
    assert len(db.list_students()) == 1
    assert profiles.avatar_of({"avatar": "dragon"}) == "fox"
    assert profiles.daily_limit({"daily_limit": None}) == 120
    assert [profiles.allowed_limit({"daily_limit": n}) for n in (5, 90, 999)] == [25, 90, 240]


def test_subject_names_are_unique_per_student(sid):
    graphs = subjects.create(sid, " Graphs ")
    cooking = subjects.create(sid, "Cooking")
    with pytest.raises(ValueError, match="already have a subject called GRAPHS"):
        subjects.create(sid, "GRAPHS")
    with pytest.raises(ValueError, match="Enter a subject name"):
        subjects.create(sid, "  ")
    for name in ("cooking", " "):
        with pytest.raises(ValueError, match="not already using"):
            subjects.rename(sid, graphs, name)
    subjects.rename(sid, graphs, "GRAPHS")          # changing only the capitals is fine
    assert subjects.names(sid) == {cooking: "Cooking", graphs: "GRAPHS"}
    assert subjects.create(db.add_student("Two", "BSc"), "Graphs")


@pytest.mark.parametrize("days, state, urgency", [
    (-1, "passed", None), (0, "today", "high"), (1, "ahead", "high"), (7, "ahead", "high"),
    (8, "ahead", "medium"), (21, "ahead", "medium"), (22, "ahead", "low")])
def test_exam_status(days, state, urgency):
    status = subjects.exam_status((TODAY + timedelta(days=days)).isoformat(), TODAY)
    assert status == {"state": state, "days": days, "urgency": urgency}


@pytest.mark.parametrize("days, state", [
    (-1, "overdue"), (0, "today"), (1, "soon"), (2, "soon"), (3, "later")])
def test_due_status(days, state):
    deadline = (TODAY + timedelta(days=days)).isoformat()
    assert planner.due_status(deadline, TODAY) == {"state": state, "days": days}


def test_session_state_changes_when_its_time_is_over():
    session = {"status": "planned", "start_time": "2030-01-05T16:35", "minutes": 25}
    assert planner.session_state(session, NOW) == "planned"             # ends right now
    assert planner.session_state(session, NOW + timedelta(minutes=1)) == "missed"
    assert planner.session_state({**session, "status": "done"}, NOW) == "done"


@pytest.fixture
def week(sid):
    """One overdue task and one for later, with done, missed and planned sessions."""
    late = db.add_task(sid, "Late", "2030-01-04", 25)
    later = db.add_task(sid, "Later", "2030-01-20", 100, db.add_subject(sid, "Graphs"))
    db.replace_planned_for(sid, [later], [
        {"task_id": later, "minutes": 25, "start_time": start, "topic": topic}
        for start, topic in (("2030-01-04T18:00", "A"), ("2030-01-05T10:00", "B"),
                             ("2030-01-05T18:00", "Revision: C"), ("2030-01-06T18:00", None))])
    db.complete_session(db.get_sessions(sid)[0]["id"], NOW)
    return late, later


def test_sessions_and_topics(sid, week):
    assert [s["state"] for s in planner.unfinished_sessions(sid, NOW)] == [
        "missed", "planned", "planned"]
    upcoming = planner.upcoming_sessions(sid, NOW)
    assert [planner.session_topic(s) for s in upcoming] == ["Revision: C", "Later"]
    assert [planner.study_topic(s) for s in upcoming] == ["C", "Later"]


def test_tasks(sid, week):
    late, later = week
    assert [t["id"] for t in planner.tasks_by_deadline(sid)] == [late, later]
    assert planner.task_labels(sid) == {late: "Late", later: "Later (Graphs)"}
    task = planner.add_task(sid, "  New ", date(2030, 2, 1), 30.0)
    assert db.get_tasks(sid)[-1]["id"] == task and db.get_tasks(sid)[-1]["title"] == "New"
    with pytest.raises(ValueError, match="Enter a task name"):
        planner.add_task(sid, " ", date(2030, 2, 1), 30)
    with pytest.raises(ValueError, match="at least one task"):
        planner.build_schedule(sid, [], time(18, 0))


def test_today_and_study_plan(sid, week):
    db.set_daily_limit(sid, 25)
    db.add_quiz_result(sid, "A", 2, 3)
    assert progress.today_stats(sid, NOW) == {
        "studied": 25, "limit": 25, "reached": True, "due_soon": 1, "quizzes": 1,
        "average": 67}
    plan = progress.study_plan(sid, now=NOW)
    assert (plan["sessions"], plan["sessions_done"]) == (4, 1)
    assert [(t["title"], t["fraction"], t["sessions_done"]) for t in plan["tasks"]] == [
        ("Late", 0, 0), ("Later", 0.25, 1)]
    assert [s["state"] for s in plan["tasks"][1]["sessions"]] == [
        "done", "missed", "planned", "planned"]
    db.complete_task(week[0])
    assert progress.study_plan(sid, now=NOW)["tasks"][0]["fraction"] == 1.0


def test_new_student_has_no_numbers(sid):
    stats = progress.today_stats(sid, NOW)
    assert (stats["studied"], stats["average"], stats["reached"]) == (0, None, False)
    assert progress.overview(sid)["average"] is None
    assert progress.study_plan(sid)["tasks"] == []


def test_overview_groups_attempts_by_topic(sid):
    graphs = db.add_subject(sid, "Graphs")
    for topic, score, subject in (("Nodes", 1, graphs), ("nodes", 5, graphs), ("Rice", 5, None)):
        db.add_quiz_result(sid, topic, score, 5, [], subject)
    everything, one = progress.overview(sid), progress.overview(sid, graphs)
    assert (everything["average"], one["average"]) == (73, 60)
    assert [[a["score"] for a in attempts] for attempts in one["attempts"].values()] == [[5, 1]]


def test_plan_needs_an_exam_date(sid):
    db.add_subject(sid, "Graphs")
    with pytest.raises(ValueError, match="Choose your exam date first"):
        planner.plan_subject(sid, db.list_subjects(sid)[0], ["A"], None, 50, time(18, 0))


def test_plan_messages():
    result = {"tasks": 3, "sessions": 6, "removed": 0, "skipped": 0, "total": 100,
              "capacity": 100, "unscheduled": {}}
    assert [kind for kind, _ in planner.plan_messages(result)] == ["success"]
    result.update(removed=2, skipped=1, total=101, unscheduled={"A": 25})
    assert [kind for kind, _ in planner.plan_messages(result)] == [
        "success", "info", "info", "warning", "warning"]


def test_material_and_notes(sid):
    assert material.pasted_file(" My: notes/1 ", "text") == ("My notes1.txt", b"text")
    for title, text in (("", "text"), ("../", "text"), ("Title", "  ")):
        with pytest.raises(ValueError, match="title and some notes"):
            material.pasted_file(title, text)
    assert material.notes_title(" ", ["a.pdf", "b.docx"]) == "a, b"
    assert len(material.notes_title("x" * 200, [])) == 80
    assert (material.notes_file_name("A/B"), material.notes_file_name("?")) == (
        "AB.md", "notes.md")
    long_topic = "Topic " * 30
    material.save_notes(sid, long_topic, "content")
    assert material.saved_notes_on(sid, long_topic.upper())["content"] == "content"
    assert material.saved_notes_on(sid, "Other") is None


def test_search_covers_everything_when_a_subject_is_empty(sid):
    graphs, empty = db.add_subject(sid, "Graphs"), db.add_subject(sid, "Empty")
    library.add_file(sid, graphs, "a.txt", b"A graph has nodes.")
    assert material.scope_of(sid, graphs) == graphs
    assert material.scope_of(sid, empty) is None
    assert material.file_names(sid) == ["a.txt"]


def test_quiz_review():
    questions = [{"question": str(n), "options": list("ABCD"), "answer": "A",
                  "explanation": ""} for n in range(4)]
    result = quizzes.review(questions, ["A", "A", "A", None])
    assert (result["score"], result["total"], result["percent"]) == (3, 4, 75)
    assert [q["correct"] for q in result["questions"]] == [True, True, True, False]
    assert [quizzes.verdict(p)[2:].split()[0] for p in (75, 74, 60, 59)] == [
        "Great", "Nearly", "Nearly", "Keep"]


def test_chat_saves_the_question_and_answer(sid, monkeypatch):
    monkeypatch.setattr(retrieval_agent, "answer", lambda *args, **kwargs: {
        "answer": "Reply.", "sources": ["a.txt", "b.txt"]})
    reply = chat.ask(sid, "Why?")
    assert reply == "Reply.\n\n*Material searched: a.txt, b.txt*"
    assert [(m["role"], m["message"]) for m in db.get_interactions(sid)] == [
        ("user", "Why?"), ("assistant", reply)]
