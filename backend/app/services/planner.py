"""Tasks, study sessions and plans."""
from datetime import date, datetime, timedelta

from app.core.errors import RuleError
from app.agents import subject_planner, time_agent
from app.database import db
from app.services import profiles, subjects
from app.utils import clock

REVISION = subject_planner.REVISION


def study_today(student_id, now=None):
    """Minutes studied today, the daily limit, and whether it has been reached."""
    limit = profiles.daily_limit(db.get_student(student_id))
    studied = time_agent.minutes_today(db.get_sessions(student_id), now or clock.now())
    return {"studied": studied, "limit": limit, "reached": studied >= limit}


def reminders(student_id, now=None):
    return time_agent.reminders(
        db.get_tasks(student_id), db.get_sessions(student_id), now or clock.now(),
        db.get_student(student_id).get("daily_limit"))


# ---- Tasks ----

def add_task(student_id, title, deadline, minutes, subject_id=None):
    if not title.strip():
        raise RuleError("Enter a task name.")
    return db.add_task(student_id, title.strip(), deadline.isoformat(), int(minutes),
                       subject_id)


def tasks_by_deadline(student_id):
    return sorted(db.get_tasks(student_id), key=lambda t: t["deadline"])


def task_labels(student_id):
    """Pending tasks as {id: 'Title (Subject)'}."""
    names = subjects.names(student_id)
    return {t["id"]: t["title"] + (f" ({names[t['subject_id']]})"
                                   if t["subject_id"] in names else "")
            for t in db.get_tasks(student_id)}


def due_status(deadline, today=None):
    """state is overdue, today, soon (within 2 days) or later."""
    days = (date.fromisoformat(deadline) - (today or clock.today())).days
    state = ("overdue" if days < 0 else "today" if days == 0
             else "soon" if days <= 2 else "later")
    return {"state": state, "days": days}


def due_soon_count(student_id, today=None):
    """Pending tasks that are overdue or due within 2 days."""
    return sum(due_status(t["deadline"], today)["state"] != "later"
               for t in db.get_tasks(student_id))


# ---- Sessions ----

def session_state(session, now=None):
    """done, missed (its time is over) or planned."""
    if session["status"] == "done":
        return "done"
    end = datetime.fromisoformat(session["start_time"]) + timedelta(
        minutes=session["minutes"])
    return "missed" if end < (now or clock.now()) else "planned"


def unfinished_sessions(student_id, now=None):
    """Sessions not done yet, soonest first, each with its state."""
    now = now or clock.now()
    return [{**s, "state": session_state(s, now)} for s in db.get_sessions(student_id)
            if s["status"] == "planned"]


def upcoming_sessions(student_id, now=None):
    """Planned sessions that have not ended yet, soonest first."""
    return [s for s in unfinished_sessions(student_id, now) if s["state"] == "planned"]


def session_topic(session):
    return session.get("topic") or session["title"]


def study_topic(session):
    """The topic to study. A revision session counts for the topic it revises."""
    return session_topic(session).removeprefix(REVISION)


def build_schedule(student_id, task_ids, start):
    """Plan the chosen tasks. Returns the minutes that did not fit, by task."""
    if not task_ids:
        raise RuleError("Choose at least one task to schedule.")
    return time_agent.replan(student_id, start, study_today(student_id)["limit"],
                             task_ids=set(task_ids))


# ---- Plan for a subject ----

def plan_subject(student_id, subject, topics, exam, minutes_per_topic, start):
    if exam is None:
        raise RuleError("Choose your exam date first.")
    limit = profiles.daily_limit(db.get_student(student_id))
    return subject_planner.create_plan(student_id, subject, topics, exam,
                                       minutes_per_topic, start, limit)


def plan_messages(result):
    """What to tell the student about a new plan, as (kind, text)."""
    messages = [("success", f"Plan created: {result['tasks']} tasks and "
                            f"{result['sessions']} sessions. See them on the Planner page.")]
    if result["removed"]:
        messages.append(("info", f"Replaced {result['removed']} tasks from your earlier plan."))
    if result["skipped"]:
        messages.append(("info", f"{result['skipped']} topics were already in progress and "
                                 "were kept as they are."))
    if result["total"] > result["capacity"]:
        messages.append(("warning", f"This plan needs {result['total']} minutes but you can "
                                    f"study about {result['capacity']} before the exam at "
                                    "your daily limit. Choose fewer topics or less time "
                                    "per topic."))
    for name, left in result["unscheduled"].items():
        messages.append(("warning", f"{name}: {left} minutes do not fit in the next two "
                                    "weeks. They will be planned when you rebuild the "
                                    "schedule on the Planner page."))
    return messages
