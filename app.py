import streamlit as st

from config import BASE_DIR
from database import db
from rag import library
from ui import subjects_view
from ui import (chat_view, library_view, notes_view, planner_view,
                profile_view, progress_view, quiz_view, session_view, today_view)

st.set_page_config(page_title="Student Learning Assistant", page_icon="🎓",
                   layout="wide")

db.init_db()
library.migrate_legacy()  # moves the old shared library to the first profile
st.logo(str(BASE_DIR / "assets" / "logo.svg"), size="large")

st.markdown("""
<style>
.stApp {--bg: radial-gradient(1200px 600px at 10% -10%, #16224A 0%, #0B1020 55%) fixed;
    background: var(--bg);}
[data-testid="stToolbar"] {visibility: hidden;}
[data-testid="stExpandSidebarButton"], [data-testid="stHeaderLogoContainer"] {visibility: visible;}
[data-testid="stExpandSidebarButton"] {background: #1B2646; border-radius: 12px;}
[data-testid="stHeader"] {background: var(--bg);}
[data-testid="stMainBlockContainer"] {padding-top: 3.5rem;}
[data-testid="stCaptionContainer"] {margin-top: -0.6rem;}
[data-testid="stMetric"] {background: #111833;}
[data-testid="stSidebar"] {background: #0E1426; border-right: 1px solid #1F2A47;}
[data-testid="stSidebarNavLink"] {padding: 0.7rem 1rem; margin: 0.2rem 0;
    border-radius: 14px; transition: transform 0.2s, background 0.2s;}
[data-testid="stSidebarNavLink"]:hover {background: #1B2646; transform: translateX(6px);}
[data-testid="stSidebarNavLink"][aria-current="page"]
    {background: linear-gradient(90deg, #2B4FA8, #3B6FE0);}
[data-testid="stSidebarNavLink"] span {font-size: 1.1rem; font-weight: 600;}
.stButton button, .stFormSubmitButton button, .stDownloadButton button {
    border-radius: 14px; padding: 0.6rem 1.6rem; border: 1px solid #2A3A66;
    background: #161F38; transition: transform 0.2s, box-shadow 0.2s;}
.stButton button:hover, .stFormSubmitButton button:hover, .stDownloadButton button:hover {
    transform: scale(1.04); box-shadow: 0 6px 20px #4C8DFF40; border-color: #4C8DFF;}
[data-testid^="stBaseButton-primary"] {
    background: linear-gradient(135deg, #3B6FE0, #7B5CFF) !important; border: none !important;}
[data-testid="stForm"] {border-radius: 18px; box-shadow: 0 6px 24px #00000050;}
</style>
""", unsafe_allow_html=True)

profile_view.pick_default()
if "student_id" not in st.session_state:
    profile_view.show_welcome()
    st.stop()

profile_view.show_bubble()

items = [
    (today_view, "Today", "today"), (subjects_view, "Subjects", "category"), (library_view, "Library", "library_books"),
    (notes_view, "Notes", "edit_note"), (chat_view, "Chat", "chat"),
    (quiz_view, "Quiz", "quiz"), (progress_view, "Progress", "trending_up"),
    (planner_view, "Planner", "calendar_month"), (session_view, "Study", "school"),
]
pages = {
    title: st.Page(view.show, title=title, icon=f":material/{icon}:",
                   url_path=title.lower())
    for view, title, icon in items
}
st.session_state.nav_pages = pages
page = st.navigation(list(pages.values()))
page.run()

with st.sidebar:
    planner_view.show_reminders(st.session_state.student_id)