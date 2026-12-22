from datetime import date, datetime, time, timedelta

from database import db

SESSION, SHORT_BREAK, LONG_BREAK = 25, 5, 15
MAX_DAILY = 240
DAY_END = time(22, 0)


def minutes_today(sessions, now):
    """Minutes of study already marked done today."""
    return sum(s["minutes"] for s in sessions
               if s["status"] == "done" and s["start_time"][:10] == now.date().isoformat())


def build_schedule(tasks, now, start, daily_limit, done_today=0):
    daily_limit = min(daily_limit, MAX_DAILY)
    queue = sorted(tasks, key=lambda t: t["deadline"])
    left = {t["id"]: t["remaining"] for t in queue}
    sessions = []
    for offset in range(14):
        day = now.date() + timedelta(days=offset)
        clock = datetime.combine(day, start)
        used, count = 0, 0
        if offset == 0:
            soonest = now.replace(second=0, microsecond=0) + timedelta(minutes=5)
            clock, used = max(clock, soonest), done_today
        for task in queue:
            if date.fromisoformat(task["deadline"]) < day:
                continue
            while left[task["id"]] > 0:
                minutes = min(SESSION, left[task["id"]], daily_limit - used)
                end = clock + timedelta(minutes=minutes)
                if minutes <= 0 or end > datetime.combine(day, DAY_END):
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


def replan(student_id, start, daily_limit, now=None):
    now = now or datetime.now()
    done_today = minutes_today(db.get_sessions(student_id), now)
    sessions, unscheduled = build_schedule(
        db.get_tasks(student_id), now, start, daily_limit, done_today)
    db.replace_planned(student_id, sessions)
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
            messages.append(f"Due in {days} day(s): {t['title']}")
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
        messages.append(f"{missed} missed session(s). Update your schedule.")
    return messages