from datetime import date, datetime, time, timedelta

import streamlit as st

from agents import time_agent
from database import db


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
        db.get_tasks(student_id), db.get_sessions(student_id), datetime.now(), limit)
    planner = st.session_state.get("nav_pages", {}).get("Planner")
    for message in messages:
        if planner is not None:
            st.page_link(planner, label=message, icon="⚠️")
        else:
            st.warning(message)


def show():
    st.header("Study Planner")
    student_id = st.session_state.get("student_id")
    if student_id is None:
        st.warning("Create or select a student on the Profile page first.")
        return

    limit = db.get_student(student_id).get("daily_limit") or 120
    studied = time_agent.minutes_today(db.get_sessions(student_id), datetime.now())
    st.caption(f"Today: {studied} of {limit} minutes studied. "
               "Change your daily limit in your profile (top right).")
    if studied >= limit:
        st.warning("You have reached your daily limit. Take a break! "
                   "You can still carry on if you want to.")

    with st.form("task", clear_on_submit=True):
        title = st.text_input("Task")
        deadline = st.date_input("Deadline", min_value=date.today())
        minutes = st.number_input("Minutes needed", 10, 600, 60)
        if st.form_submit_button("Add task") and title.strip():
            db.add_task(student_id, title.strip(), deadline.isoformat(), int(minutes))
            st.success("Task added. Now update the schedule.")

    tasks = db.get_tasks(student_id)
    if tasks:
        st.subheader("Your tasks")
        for task in sorted(tasks, key=lambda t: t["deadline"]):
            overdue = date.fromisoformat(task["deadline"]) < date.today()
            c1, c2 = st.columns([6, 2], vertical_alignment="center")
            flag = "🔴 Overdue" if overdue else "Due"
            c1.markdown(f"**{task['title']}**  \n{flag} {task['deadline']} "
                        f"· {task['remaining']} min left")
            if c2.button("✅ Mark task done", key=f"task{task['id']}"):
                db.complete_task(task["id"])
                st.rerun()

    start = st.time_input("Start at", time(18, 0))
    if st.button("Build / update schedule"):
        unscheduled = time_agent.replan(student_id, start, limit)
        for name, left in unscheduled.items():
            st.error(f"{name}: {left} minutes don't fit. "
                     "Extend the deadline or reduce the work.")

    planned = [s for s in db.get_sessions(student_id) if s["status"] == "planned"]
    if not planned:
        st.info("No sessions planned.")
        return

    st.subheader("Planned sessions")
    now = datetime.now()
    missed_count = 0
    for s in planned:
        begin = datetime.fromisoformat(s["start_time"])
        missed = begin + timedelta(minutes=s["minutes"]) < now
        c1, c2, c3 = st.columns([5, 2, 2], vertical_alignment="center")
        c1.markdown(f"**{begin:%d %b, %H:%M}** · {s['title']}")
        c2.write(f"{s['minutes']} min")
        if missed:
            missed_count += 1
            c3.markdown("🔴 **Missed**")
        elif c3.button("✅ Mark done", key=f"done{s['id']}"):
            db.complete_session(s["id"])
            st.rerun()
    if missed_count:
        st.warning(f"{missed_count} missed session(s). "
                   "Click Build / update schedule to move them to a new time.")