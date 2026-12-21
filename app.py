import streamlit as st

from database import db
from ui import (chat_view, library_view, planner_view, profile_view,
                progress_view, quiz_view, today_view)

st.set_page_config(page_title="Student Learning Assistant", page_icon="🎓",
                   layout="wide")
db.init_db()

st.markdown("""
<style>
[data-testid="stSidebar"] {background: linear-gradient(180deg, #BBDEFB, #E3F2FD);}
[data-testid="stSidebarNavLink"] {padding: 0.7rem 1rem; margin: 0.2rem 0;
    border-radius: 12px; background: white; transition: transform 0.2s;}
[data-testid="stSidebarNavLink"]:hover {transform: translateX(6px);}
[data-testid="stSidebarNavLink"] span {font-size: 1.15rem; font-weight: 600;}
.stButton button, .stFormSubmitButton button {border-radius: 12px;
    padding: 0.6rem 1.6rem; border: 2px solid #1565C0; transition: transform 0.2s;}
.stButton button:hover, .stFormSubmitButton button:hover {transform: scale(1.05);}
[data-testid="stForm"] {border-radius: 16px; box-shadow: 0 4px 16px #1565C025;}
[data-testid="stRadio"] label {padding: 0.3rem 0;}
</style>
""", unsafe_allow_html=True)

items = [
    (today_view, "Today", "today"), (profile_view, "Profile", "person"),
    (library_view, "Library", "library_books"), (chat_view, "Chat", "chat"),
    (quiz_view, "Quiz", "quiz"), (progress_view, "Progress", "trending_up"),
    (planner_view, "Planner", "calendar_month"),
]
page = st.navigation([
    st.Page(view.show, title=title, icon=f":material/{icon}:", url_path=title.lower())
    for view, title, icon in items
])
page.run()

if "student_id" in st.session_state:
    student = db.get_student(st.session_state.student_id)
    st.sidebar.success(f"Active: {student['name']}")
    with st.sidebar:
        planner_view.show_reminders(student["id"])