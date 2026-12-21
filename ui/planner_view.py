from datetime import date, datetime, time

import streamlit as st

from agents import time_agent
from database import db


@st.fragment(run_every="60s")
def show_reminders(student_id):
    for message in time_agent.reminders(
            db.get_tasks(student_id), db.get_sessions(student_id), datetime.now()):
        st.warning(message)


def show():
    st.header("Study Planner")
    student_id = st.session_state.get("student_id")
    if student_id is None:
        st.warning("Create or select a student on the Profile page first.")
        return

    with st.form("task", clear_on_submit=True):
        title = st.text_input("Task")
        deadline = st.date_input("Deadline", min_value=date.today())
        minutes = st.number_input("Minutes needed", 10, 600, 60)
        if st.form_submit_button("Add task") and title.strip():
            db.add_task(student_id, title.strip(), deadline.isoformat(), int(minutes))
            st.success("Task added. Now update the schedule.")

    start = st.time_input("I usually start studying at", time(18, 0))
    limit = st.slider("Maximum study minutes per day", 25, 240, 120)
    if st.button("Build / update schedule"):
        unscheduled = time_agent.replan(student_id, start, limit)
        for name, left in unscheduled.items():
            st.error(f"{name}: {left} minutes don't fit. "
                     "Extend the deadline or reduce the work.")

    planned = [s for s in db.get_sessions(student_id) if s["status"] == "planned"]
    if not planned:
        st.info("No sessions planned.")
        return
    st.dataframe([{"Start": s["start_time"].replace("T", " "),
                   "Minutes": s["minutes"], "Task": s["title"]} for s in planned])
    labels = {s["id"]: f"{s['start_time'].replace('T', ' ')} - {s['title']}"
              for s in planned}
    chosen = st.selectbox("Finished a session?", list(labels), format_func=labels.get)
    if st.button("Mark as done"):
        db.complete_session(chosen)
        st.rerun()