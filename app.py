import streamlit as st

from database import db
from ui import chat_view, planner_view, profile_view, progress_view, quiz_view, today_view

st.set_page_config(page_title="Student Learning Assistant", page_icon="🎓")
db.init_db()

pages = {
    "Today": today_view.show,
    "Profile": profile_view.show,
    "Chat": chat_view.show,
    "Quiz": quiz_view.show,
    "Progress": progress_view.show,
    "Planner": planner_view.show,
}
page = st.sidebar.radio("Go to", list(pages))
pages[page]()

if "student_id" in st.session_state:
    student = db.get_student(st.session_state.student_id)
    st.sidebar.success(f"Active: {student['name']}")
    with st.sidebar:
        planner_view.show_reminders(student["id"])