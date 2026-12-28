import json
import math
from datetime import timedelta

from app.core.errors import RuleError
from app.agents import time_agent
from app.database import db
from app.rag import retriever
from app.utils import clock
from app.utils.llm_client import ask_llm

SESSION = time_agent.SESSION
REVISION = "Revision: "


def syllabus_for(student_id, subject, count):
    """Ask the AI for the main topics of a subject, in a sensible learning order."""
    found = retriever.search(student_id, subject["name"], top_k=40,
                             subject_id=subject["id"])
    if not found:
        raise RuleError("This subject has no study material yet.")
    context = "\n\n".join(p["text"] for p in found)
    prompt = (
        f"Using ONLY the study material below, list up to {count} main topics a "
        f"student must learn for '{subject['name']}', in a sensible learning order "
        "(basics first). Each topic is 3 to 7 words. Return only a JSON list of "
        f"strings.\n\nStudy material:\n{context}")
    reply = ask_llm(prompt, timeout=60)
    topics, seen = [], set()
    for item in json.loads(reply[reply.find("["):reply.rfind("]") + 1]):
        text = str(item).strip()
        if text and text.casefold() not in seen:
            seen.add(text.casefold())
            topics.append(text)
    return topics[:count]


def plan_specs(subject_name, topics, exam, today, minutes_per_topic, daily_limit):
    """Turn topics into tasks spread over the weeks before the exam.

    Each topic gets its own window of days. The last days are kept for revision."""
    days_left = (exam - today).days
    if days_left < 3:
        raise RuleError("The exam is too soon to plan. Choose a date at least "
                         "3 days away.")
    n = len(topics)
    revision_days = min(7, max(1, days_left // 5))
    study_days = max(1, days_left - revision_days)
    sessions_per_topic = math.ceil(minutes_per_topic / SESSION)

    specs = []
    for i, topic in enumerate(topics):
        first = (i * study_days) // n
        last = max(first, math.ceil((i + 1) * study_days / n))
        specs.append({
            "title": f"{subject_name}: {topic}", "source": "plan",
            "start_date": (today + timedelta(days=first)).isoformat(),
            "deadline": (today + timedelta(days=last)).isoformat(),
            "minutes": minutes_per_topic, "topics": [topic] * sessions_per_topic})

    sessions = min(8, max(2, n // 2))
    specs.append({
        "title": f"{subject_name}: revision", "source": "revision",
        "start_date": (exam - timedelta(days=revision_days)).isoformat(),
        "deadline": (exam - timedelta(days=1)).isoformat(),
        "minutes": SESSION * sessions,
        "topics": [REVISION + topics[(k * n) // sessions] for k in range(sessions)]})

    capacity = days_left * min(daily_limit, time_agent.MAX_DAILY)
    return specs, {"total": sum(s["minutes"] for s in specs), "capacity": capacity,
                   "revision_days": revision_days}


def create_plan(student_id, subject, topics, exam, minutes_per_topic, start_time,
                daily_limit, now=None):
    """Replace the subject's old plan, create tasks and build their sessions.

    If anything goes wrong, the old plan and exam date stay as they were."""
    now = now or clock.now()
    topics = [t.strip() for t in topics if t.strip()]
    if not topics:
        raise RuleError("Add at least one topic.")
    with db.transaction():
        removed = db.delete_plan_tasks(student_id, subject["id"])

        # Topics already in progress from an earlier plan are not planned twice
        in_progress = {t.casefold() for task in db.get_all_tasks(student_id)
                       if task["subject_id"] == subject["id"] and task["source"] == "plan"
                       for t in json.loads(task["topics"] or "[]")}
        fresh = [t for t in topics if t.casefold() not in in_progress]
        if not fresh:
            raise RuleError("All of these topics are already in progress.")

        specs, stats = plan_specs(subject["name"], fresh, exam, now.date(),
                                  minutes_per_topic, daily_limit)
        db.set_exam_date(student_id, subject["id"], exam.isoformat())
        ids = {db.add_task(student_id, s["title"], s["deadline"], s["minutes"],
                           subject["id"], s["source"], json.dumps(s["topics"]),
                           s["start_date"]) for s in specs}
        unscheduled = time_agent.replan(student_id, start_time, daily_limit, now, ids)
        sessions = sum(1 for s in db.get_sessions(student_id) if s["task_id"] in ids)
        return {"tasks": len(ids), "sessions": sessions, "unscheduled": unscheduled,
                "removed": removed, "skipped": len(topics) - len(fresh), **stats}
