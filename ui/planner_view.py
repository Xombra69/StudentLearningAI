from datetime import date, datetime, time, timedelta

import streamlit as st

from agents import time_agent
from database import db
from utils import clock


@st.fragment(run_every="60s")
def show_reminders(student_id):
    st.markdown("""
    <style>
    [data-testid="stSidebar"] [data-testid="stPageLink-NavLink"] {
        background: #2E2A1C; border: 1px solid #6B5A1E; border-radius: 14px;
        padding: 0.7rem 1rem; margin-bottom: 0.4rem; transition: transform 0.2s;}
    [data-testid="stSidebar"] [data-testid="stPageLink-NavLink"]:hover {
        transform: translateX(4px); border-color: #FFD54F;}
    [data-testid="stSidebar"] [data-testid="stPageLink-NavLink"] p {color: #FFD54F;}
    </style>
    """, unsafe_allow_html=True)
    limit = db.get_student(student_id).get("daily_limit")
    messages = time_agent.reminders(
        db.get_tasks(student_id), db.get_sessions(student_id), clock.now(), limit)
    planner = st.session_state.get("nav_pages", {}).get("Planner")
    for message in messages:
        if planner is not None:
            st.page_link(planner, label=message, icon="⚠️")
        else:
            st.warning(message)


def due_badge(deadline):
    days = (date.fromisoformat(deadline) - clock.today()).days
    if days < 0:
        return f":red-badge[Overdue by {-days} day{'s' * (days != -1)}]"
    if days == 0:
        return ":orange-badge[Due today]"
    color = "orange" if days <= 2 else "gray"
    return f":{color}-badge[Due in {days} day{'s' * (days != 1)}]"


def subject_names(student_id):
    return {s["id"]: s["name"] for s in db.list_subjects(student_id)}


def subject_badge(names, row):
    name = names.get(row.get("subject_id"))
    return f" &nbsp; :blue-badge[{name}]" if name else ""


def show_tasks(student_id):
    tasks = db.get_tasks(student_id)
    if not tasks:
        return
    names = subject_names(student_id)
    st.subheader("Your tasks")
    for task in sorted(tasks, key=lambda t: t["deadline"]):
        with st.container(border=True):
            c1, c2 = st.columns([4, 1], vertical_alignment="center")
            c1.markdown(f"**{task['title']}** &nbsp; {due_badge(task['deadline'])}"
                        f"{subject_badge(names, task)}  \n"
                        f":gray[{task['deadline']} · {task['remaining']} min left]")
            if c2.button("Done", icon=":material/check:", key=f"task{task['id']}",
                         help="Mark the whole task as done"):
                db.complete_task(task["id"])
                st.rerun()


def show_sessions(student_id):
    planned = [s for s in db.get_sessions(student_id) if s["status"] == "planned"]
    names = subject_names(student_id)
    if not planned:
        st.info("No sessions planned yet. Add a task, then build your schedule.")
        return

    st.subheader("Planned sessions")
    now = clock.now()
    missed_count = 0
    day = box = None
    for s in planned:
        begin = datetime.fromisoformat(s["start_time"])
        if begin.date() != day:
            day = begin.date()
            box = st.container(border=True)
            box.markdown(f"**{'Today' if day == now.date() else f'{day:%A, %d %b}'}**")
        missed = begin + timedelta(minutes=s["minutes"]) < now
        c1, c2, c3, c4 = box.columns([4, 1, 2, 2], vertical_alignment="center")
        topic = f"  \n:gray[{s['topic']}]" if s.get("topic") else ""
        c1.markdown(f"**{begin:%H:%M}** · {s['title']}{subject_badge(names, s)}{topic}")
        c2.markdown(f":gray[{s['minutes']} min]")
        if missed:
            missed_count += 1
            c3.markdown(":red-badge[Missed]")
        else:
            if c3.button("Study", icon=":material/school:", key=f"study{s['id']}"):
                st.session_state["study_session"] = s["id"]
                st.switch_page(st.session_state.nav_pages["Study"])
            if c4.button("Mark done", icon=":material/check:", key=f"done{s['id']}"):
                db.complete_session(s["id"])
                st.rerun()
    if missed_count:
        st.warning(f"{missed_count} missed session(s). "
                   "Click Build / update schedule to move them to a new time.")

def show():
    st.header(":material/calendar_month: Study Planner")
    st.caption("Add your deadlines and I will build a timetable of 25-minute sessions "
               "with breaks, inside your daily limit.")
    student_id = st.session_state.student_id

    limit = db.get_student(student_id).get("daily_limit") or 120
    studied = time_agent.minutes_today(db.get_sessions(student_id), clock.now())
    st.progress(min(studied / limit, 1.0),
                text=f"Today: {studied} of {limit} minutes studied")
    st.caption("Change your daily limit in your profile (top right).")
    if studied >= limit:
        st.warning("You have reached your daily limit. Take a break! "
                   "You can still carry on if you want to.", icon="☕")

    with st.form("task", clear_on_submit=True):
        st.markdown("**Add a task**")
        subjects = subject_names(student_id)
        c1, c2, c3, c4 = st.columns([3, 2, 2, 2])
        title = c1.text_input("Task", placeholder="e.g. Revise SPARQL")
        subject_id = c2.selectbox(
            "Subject", [None, *subjects], key="task_subject",
            format_func=lambda i: "No subject" if i is None else subjects[i])
        deadline = c3.date_input("Deadline", min_value=clock.today())
        minutes = c4.number_input("Minutes needed", 10, 600, 60, step=10)
        if st.form_submit_button("Add task", icon=":material/add:", type="primary"):
            if title.strip():
                db.add_task(student_id, title.strip(), deadline.isoformat(), int(minutes),
                            subject_id)
                st.success("Task added. Now update the schedule.")
            else:
                st.error("Enter a task name.")

    show_tasks(student_id)

    pending = db.get_tasks(student_id)
    names = subject_names(student_id)
    titles = {t["id"]: t["title"] + (f" ({names[t['subject_id']]})"
                                     if t["subject_id"] in names else "")
              for t in pending}
    with st.container(border=True):
        chosen = st.multiselect(
            "Tasks to schedule", list(titles), default=list(titles),
            format_func=titles.get, placeholder="Add a task first",
            help="Tasks you leave out keep their existing sessions.")
        c1, c2 = st.columns([1, 2], vertical_alignment="bottom")
        start = c1.time_input("Start at", time(18, 0))
        if c2.button("Build / update schedule", icon=":material/event_repeat:"):
            if not chosen:
                st.error("Choose at least one task to schedule.")
            else:
                with st.spinner("Planning your sessions and their topics..."):
                    unscheduled = time_agent.replan(
                        student_id, start, limit, task_ids=set(chosen))
                for name, left in unscheduled.items():
                    st.error(f"{name}: {left} minutes don't fit. "
                             "Extend the deadline or reduce the work.")

    show_sessions(student_id)
