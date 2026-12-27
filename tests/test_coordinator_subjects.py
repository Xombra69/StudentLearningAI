import json
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path

from agents import quiz_agent, retrieval_agent
from coordinator import coordinator
from database import db

calls = {}
retrieval_agent.answer = lambda student_id, question, detailed=True, subject_id=None: (
    calls.update(answer=(question, subject_id)) or {"answer": "Explained.", "sources": []})
quiz_agent.generate_quiz = lambda topic, count, student_id=None, subject_id=None: (
    calls.update(quiz=(topic, subject_id)) or ["question"])

now = datetime(2030, 1, 1, 10, 0)
today = now.date()


def add_subject(sid, name, exam_in, topics):
    subject = db.add_subject(sid, name)
    if exam_in is not None:
        db.set_exam_date(subject, (today + timedelta(days=exam_in)).isoformat())
    task = db.add_task(sid, f"{name} plan", "2030-03-01", 25 * len(topics), subject, "plan",
                       json.dumps(topics))
    return subject, task


def master(sid, subject, topics):
    for topic in topics:
        db.add_quiz_result(sid, topic, 5, 5, [], subject)


with tempfile.TemporaryDirectory() as folder:
    db.DB_PATH = Path(folder) / "test.db"
    db.init_db()
    sid = db.add_student("Test", "BSc")
    topics = {name: [f"{name} topic 1", f"{name} topic 2"]
              for name in ("Alpha", "Beta", "Done", "Gamma", "Past")}
    ids = {}
    for name, exam in (("Alpha", 10), ("Beta", 30), ("Done", 2), ("Gamma", None), ("Past", -3)):
        ids[name], _ = add_subject(sid, name, exam, topics[name])
    master(sid, ids["Done"], topics["Done"])

    def chosen():
        focus = coordinator.pick_subject(sid, today)
        return focus[1]["name"] if focus else None

    print("--- Which subject comes first ---")
    print("Nearest exam, ignoring finished subjects:", chosen())
    master(sid, ids["Alpha"], topics["Alpha"])
    print("After Alpha is mastered:", chosen())
    master(sid, ids["Beta"], topics["Beta"])
    print("No exam dates left (Past exam is over):", chosen())
    master(sid, ids["Gamma"], topics["Gamma"])
    master(sid, ids["Past"], topics["Past"])
    print("Everything mastered:", chosen())

    print("--- Following the plan inside a subject ---")
    other = db.add_student("Other", "BSc")
    subject, task = add_subject(other, "Alpha", 10, topics["Alpha"])

    def step(label):
        decision = coordinator.plan(other, 30, now, lambda topic: "notes.docx")
        output = coordinator.run(other, decision)
        print(f"{label}: {decision['action']} | {decision['topic']} | {decision['subject']}")
        return decision, output

    decision, output = step("Nothing done yet")
    print("Explained inside the subject:", calls["answer"] == ("Explain Alpha topic 1", subject))
    print("Log:", decision["log"][0])

    db.replace_planned_for(other, [task], [
        {"task_id": task, "minutes": 25, "topic": "Alpha topic 1",
         "start_time": "2030-01-01T08:00"}])
    db.complete_session(db.get_sessions(other)[0]["id"])
    decision, output = step("After studying topic 1")
    print("Quiz made inside the subject:", calls["quiz"] == ("Alpha topic 1", subject),
          "| quiz ready:", output["quiz"])

    db.add_quiz_result(other, "Alpha topic 1", 5, 5, [], subject)
    step("After mastering topic 1")
    db.add_quiz_result(other, "Alpha topic 2", 1, 5, [("Q", "a", "b")], subject)
    step("After a weak quiz on topic 2")
    db.add_quiz_result(other, "Alpha topic 2", 5, 5, [], subject)
    step("After one good quiz (average only 60%)")
    for _ in range(2):
        db.add_quiz_result(other, "Alpha topic 2", 5, 5, [], subject)
    decision, output = step("After topic 2 average reaches 80%")
    print("Plan finished, so no subject is chosen:", decision["subject"] is None)

    print("--- Students without a plan are unchanged ---")
    plain = db.add_student("Plain", "BSc")
    decision = coordinator.plan(plain, 30, now, lambda topic: "notes.docx")
    print(decision["action"], "|", decision["subject"], "|", decision["log"][0])
