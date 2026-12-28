from datetime import datetime, time

import streamlit as st

from database import db
from services import planner, subjects as subject_rules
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
    planner_page = st.session_state.get("nav_pages", {}).get("Planner")
    for message in planner.reminders(student_id):
        if planner_page is not None:
            st.page_link(planner_page, label=message, icon="⚠️")
        else:
            st.warning(message)


def due_badge(deadline):
    due = planner.due_status(deadline)
    days = due["days"]
    if due["state"] == "overdue":
        return f":red-badge[Overdue by {-days} day{'s' * (days != -1)}]"
    if due["state"] == "today":
        return ":orange-badge[Due today]"
    color = "orange" if due["state"] == "soon" else "gray"
    return f":{color}-badge[Due in {days} day{'s' * (days != 1)}]"


def subject_badge(names, row):
    name = names.get(row.get("subject_id"))
    return f" &nbsp; :blue-badge[{name}]" if name else ""


def show_tasks(student_id):
    tasks = planner.tasks_by_deadline(student_id)
    if not tasks:
        return
    names = subject_rules.names(student_id)
    st.subheader("Your tasks")
    for task in tasks:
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
    planned = planner.unfinished_sessions(student_id)
    names = subject_rules.names(student_id)
    if not planned:
        st.info("No sessions planned yet. Add a task, then build your schedule.")
        return

    st.subheader("Planned sessions")
    today = clock.today()
    missed_count = 0
    day = box = None
    for s in planned:
        begin = datetime.fromisoformat(s["start_time"])
        if begin.date() != day:
            day = begin.date()
            box = st.container(border=True)
            box.markdown(f"**{'Today' if day == today else f'{day:%A, %d %b}'}**")
        c1, c2, c3, c4 = box.columns([4, 1, 2, 2], vertical_alignment="center")
        topic = f"  \n:gray[{s['topic']}]" if s.get("topic") else ""
        c1.markdown(f"**{begin:%H:%M}** · {s['title']}{subject_badge(names, s)}{topic}")
        c2.markdown(f":gray[{s['minutes']} min]")
        if s["state"] == "missed":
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

    today = planner.study_today(student_id)
    studied, limit = today["studied"], today["limit"]
    st.progress(min(studied / limit, 1.0),
                text=f"Today: {studied} of {limit} minutes studied")
    st.caption("Change your daily limit in your profile (top right).")
    if today["reached"]:
        st.warning("You have reached your daily limit. Take a break! "
                   "You can still carry on if you want to.", icon="☕")

    with st.form("task", clear_on_submit=True):
        st.markdown("**Add a task**")
        subjects = subject_rules.names(student_id)
        c1, c2, c3, c4 = st.columns([3, 2, 2, 2])
        title = c1.text_input("Task", placeholder="e.g. Revise SPARQL")
        subject_id = c2.selectbox(
            "Subject", [None, *subjects], key="task_subject",
            format_func=lambda i: "No subject" if i is None else subjects[i])
        deadline = c3.date_input("Deadline", min_value=clock.today())
        minutes = c4.number_input("Minutes needed", 10, 600, 60, step=10)
        if st.form_submit_button("Add task", icon=":material/add:", type="primary"):
            try:
                planner.add_task(student_id, title, deadline, minutes, subject_id)
            except ValueError as error:
                st.error(str(error))
            else:
                st.success("Task added. Now update the schedule.")

    show_tasks(student_id)

    titles = planner.task_labels(student_id)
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
                    unscheduled = planner.build_schedule(student_id, chosen, start)
                for name, left in unscheduled.items():
                    st.error(f"{name}: {left} minutes don't fit. "
                             "Extend the deadline or reduce the work.")

    show_sessions(student_id)
