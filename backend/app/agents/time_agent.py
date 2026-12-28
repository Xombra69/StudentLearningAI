import json
import math
from datetime import date, datetime, time, timedelta

from app.database import db
from app.utils import clock as app_clock

SESSION, SHORT_BREAK, LONG_BREAK = 25, 5, 15
MAX_DAILY = 240
MIN_DAYS, MAX_DAYS = 14, 180      # how far ahead the schedule looks
DAY_END = time(22, 0)


def minutes_today(sessions, now):
    """Minutes of study finished today.

    Sessions finished before finish times were saved count on their scheduled day."""
    return sum(s["minutes"] for s in sessions if s["status"] == "done"
               and (s.get("completed_at") or s["start_time"])[:10] == now.date().isoformat())


def next_free(clock, minutes, busy):
    """Move the clock past any existing session that it would overlap."""
    moved = True
    while moved:
        moved = False
        for b_start, b_end in busy:
            if clock < b_end and clock + timedelta(minutes=minutes) > b_start:
                clock = b_end + timedelta(minutes=SHORT_BREAK)
                moved = True
    return clock


def build_schedule(tasks, now, start, daily_limit, done_today=0, fixed=()):
    """fixed is a list of (start, minutes) for sessions that must not be disturbed."""
    daily_limit = min(daily_limit, MAX_DAILY)
    queue = sorted(tasks, key=lambda t: t["deadline"])
    left = {t["id"]: t["remaining"] for t in queue}
    sessions = []
    last = max((date.fromisoformat(t["deadline"]) for t in queue), default=now.date())
    for offset in range(min(MAX_DAYS, max(MIN_DAYS, (last - now.date()).days + 1))):
        day = now.date() + timedelta(days=offset)
        busy = sorted((s, s + timedelta(minutes=m)) for s, m in fixed if s.date() == day)
        clock = datetime.combine(day, start)
        used, count = sum(m for s, m in fixed if s.date() == day), 0
        if offset == 0:
            soonest = now.replace(second=0, microsecond=0) + timedelta(minutes=5)
            clock, used = max(clock, soonest), used + done_today
        for task in queue:
            if date.fromisoformat(task["deadline"]) < day:
                continue
            if task.get("start_date") and day < date.fromisoformat(task["start_date"]):
                continue
            while left[task["id"]] > 0:
                minutes = min(SESSION, left[task["id"]], daily_limit - used)
                if minutes <= 0:
                    break
                clock = next_free(clock, minutes, busy)
                end = clock + timedelta(minutes=minutes)
                if end > datetime.combine(day, DAY_END):
                    break
                sessions.append({"task_id": task["id"], "title": task["title"],
                                 "start_time": clock.isoformat(timespec="minutes"),
                                 "minutes": minutes})
                left[task["id"]] -= minutes
                used += minutes
                count += 1
                clock = end + timedelta(
                    minutes=LONG_BREAK if count % 4 == 0 else SHORT_BREAK)
    unscheduled = {t["title"]: left[t["id"]] for t in queue if left[t["id"]] > 0}
    return sessions, unscheduled


def assign_topics(tasks, sessions, existing, topic_maker=None, student_id=None):
    """Give every new session the next unused topic of its task."""
    for task in tasks:
        mine = [s for s in sessions if s["task_id"] == task["id"]]
        if not mine:
            continue
        topics = json.loads(task["topics"]) if task.get("topics") else []
        if not topics:
            maker = topic_maker
            if maker is None:
                from app.agents.topic_planner import topics_for

                def maker(title, count):
                    return topics_for(title, count, student_id, task.get("subject_id"))
            topics = maker(task["title"], max(1, math.ceil(task["minutes"] / SESSION)))
            db.set_task_topics(student_id, task["id"], json.dumps(topics))
        finished = sum(1 for s in existing
                       if s["task_id"] == task["id"] and s["status"] == "done")
        for number, session in enumerate(mine):
            index = finished + number
            session["topic"] = (topics[index] if index < len(topics)
                                else f"Review: {task['title']}")


def replan(student_id, start, daily_limit, now=None, task_ids=None, topic_maker=None):
    """Rebuild the sessions of the chosen tasks (all pending tasks if none chosen)."""
    now = now or app_clock.now()
    existing = db.get_sessions(student_id)
    chosen = [t for t in db.get_tasks(student_id)
              if task_ids is None or t["id"] in task_ids]
    chosen_ids = {t["id"] for t in chosen}
    fixed = []
    for s in existing:
        begin = datetime.fromisoformat(s["start_time"])
        if (s["status"] == "planned" and s["task_id"] not in chosen_ids
                and begin + timedelta(minutes=s["minutes"]) >= now):
            fixed.append((begin, s["minutes"]))
    sessions, unscheduled = build_schedule(
        chosen, now, start, daily_limit, minutes_today(existing, now), fixed)
    assign_topics(chosen, sessions, existing, topic_maker, student_id)
    db.replace_planned_for(student_id, chosen_ids, sessions)
    return unscheduled


def reminders(tasks, sessions, now, daily_limit=None):
    messages = []
    studied = minutes_today(sessions, now)
    if daily_limit and studied >= daily_limit:
        messages.append(f"You studied {studied} min today (limit {daily_limit}). "
                        "Take a break!")
    for t in tasks:
        days = (date.fromisoformat(t["deadline"]) - now.date()).days
        if days < 0:
            messages.append(f"Overdue: {t['title']}")
        elif days <= 2:
            when = ("today", "tomorrow", "in 2 days")[days]
            messages.append(f"Due {when}: {t['title']}")
    missed = 0
    for s in sessions:
        if s["status"] != "planned":
            continue
        begin = datetime.fromisoformat(s["start_time"])
        if begin + timedelta(minutes=s["minutes"]) < now:
            missed += 1
        elif begin - timedelta(minutes=15) <= now:
            messages.append(f"Study session at {begin:%H:%M}: {s['title']}")
    if missed:
        messages.append(f"{missed} missed session{'s' * (missed != 1)}. Update your schedule.")
    return messages
