"""Numbers for the Dashboard and Progress pages."""
from datetime import timedelta

from app.agents import performance_agent
from app.database import db
from app.services import planner
from app.utils import clock


def _percent(correct, total):
    return round(100 * correct / total) if total else None


def today_stats(student_id, now=None):
    now = now or clock.now()
    history = db.get_quiz_history(student_id)
    return {**planner.study_today(student_id, now),
            "due_soon": planner.due_soon_count(student_id, now.date()),
            "quizzes": len(history),
            "average": _percent(sum(q["score"] for q in history),
                                sum(q["total"] for q in history))}


def dashboard(student_id, today=None):
    history = db.get_quiz_history(student_id)
    return {**db.get_student_record(student_id),
            "quizzes": len(history),
            "average": _percent(sum(q["score"] for q in history),
                                sum(q["total"] for q in history)),
            **streaks(db.get_active_days(student_id), today or clock.today()),
            "attendance": db.get_attendance_days(student_id)}


def streaks(days, today):
    """How many days in a row: now, and the most ever. A streak is not lost before the day is over."""
    best = length = 0
    last = None
    for day in sorted(days):
        length = length + 1 if last and day - last == timedelta(days=1) else 1
        best, last = max(best, length), day
    return {"streak": length if last and today - last <= timedelta(days=1) else 0,
            "best_streak": best}


def overview(student_id, subject_id=None):
    """The analysis, plus the average score and every quiz attempt of each topic."""
    result = performance_agent.analyse(student_id, subject_id)
    attempts = {}
    for quiz in db.get_quiz_history(student_id):
        if subject_id is None or quiz["subject_id"] == subject_id:
            attempts.setdefault(quiz["topic"].casefold(), []).append(quiz)
    topics = result["topics"]
    return {"analysis": result,
            "average": _percent(sum(t["correct"] for t in topics),
                                sum(t["total"] for t in topics)),
            "attempts": {t["topic"]: attempts.get(t["topic"].casefold(), [])
                         for t in topics}}


def study_plan(student_id, subject_id=None, now=None):
    """Every task with its sessions and how much of it is finished."""
    now = now or clock.now()
    by_task = {}
    for s in db.get_sessions(student_id):
        by_task.setdefault(s["task_id"], []).append(
            {**s, "state": planner.session_state(s, now)})
    tasks = []
    for task in db.get_all_tasks(student_id):
        if subject_id is not None and task["subject_id"] != subject_id:
            continue
        sessions = by_task.get(task["id"], [])
        finished = task["status"] == "done"
        tasks.append({
            **task, "finished": finished, "sessions": sessions,
            "fraction": 1.0 if finished else min(task["done_minutes"] / task["minutes"], 1.0),
            "sessions_done": sum(s["state"] == "done" for s in sessions)})
    return {"tasks": tasks,
            "sessions": sum(len(t["sessions"]) for t in tasks),
            "sessions_done": sum(t["sessions_done"] for t in tasks)}
