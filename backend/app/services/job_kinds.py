"""What each kind of background job does. The returned value is the job's result."""
import shutil
from datetime import time

from app import config
from app.agents import notes_agent, subject_planner
from app.coordinator import coordinator
from app.core.errors import NotFound, RuleError
from app.database import db
from app.rag import library
from app.services import chat, class_quizzes, material, planner, quizzes


def write_notes(student_id, job_id, params, progress):
    topic, subject_id = params["topic"], params["subject_id"]
    sources = params["files"] or material.file_names(student_id, subject_id)
    content, truncated = notes_agent.generate_notes(
        student_id, sources, topic, progress, subject_id)
    if not content:
        raise RuleError("No text was found for that selection.")
    return {"title": material.notes_title(topic, sources), "content": content,
            "truncated": truncated}


def write_quiz(student_id, job_id, params, progress):
    return {"quiz_id": quizzes.create(student_id, params["topic"], params["count"],
                                      params["subject_id"])}


def ask_question(student_id, job_id, params, progress):
    return {"answer": chat.ask(student_id, params["question"], params["detailed"],
                               params["subject_id"])}


def suggest_topics(student_id, job_id, params, progress):
    subject = db.get_subject(student_id, params["subject_id"])
    if subject is None:
        raise NotFound("Subject")
    topics = subject_planner.syllabus_for(student_id, subject, params["count"])
    if not topics:
        raise RuleError("No topics could be found in this subject's notes.")
    return {"topics": topics}


def build_schedule(student_id, job_id, params, progress):
    unscheduled = planner.build_schedule(student_id, params["task_ids"],
                                         time.fromisoformat(params["start_time"]))
    return {"unscheduled": [{"title": t, "minutes": m} for t, m in unscheduled.items()]}


def next_activity(student_id, job_id, params, progress):
    decision = coordinator.plan(student_id, params["minutes"])
    output = coordinator.run(student_id, decision)
    quiz_id = None
    if output.get("quiz"):
        quiz_id = quizzes.store(student_id, decision["topic"], decision["questions"],
                                output["quiz"], decision["subject_id"])
    return {**{k: decision[k] for k in ("action", "topic", "reason", "subject_id", "subject",
                                        "break_notice", "log")},
            "answer": output.get("answer"), "quiz_id": quiz_id,
            "mistakes": [{"question": m["question"], "correct_answer": m["correct_answer"]}
                         for m in output.get("mistakes", [])]}


def add_files(student_id, job_id, params, progress):
    """Read uploaded files into the library. One bad file does not stop the others."""
    folder = config.UPLOAD_DIR / job_id
    if not folder.exists():
        raise RuleError("The server restarted before it could read your files. Add them again.")
    results = []
    try:
        for number, name in enumerate(params["names"], start=1):
            progress(number, len(params["names"]))
            if db.get_subject(student_id, params["subject_id"]) is None:
                raise NotFound("Subject")
            added, message = library.add_file(student_id, params["subject_id"], name,
                                              (folder / str(number)).read_bytes())
            results.append({"name": name, "added": added, "message": message})
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    return {"files": results}


KINDS = {"notes": write_notes, "quiz": write_quiz, "chat": ask_question,
         "topics": suggest_topics, "schedule": build_schedule,
         "next-activity": next_activity, "files": add_files, "class-quiz": class_quizzes.generate}


def run(kind, student_id, job_id, params, progress):
    return KINDS[kind](student_id, job_id, params, progress)
