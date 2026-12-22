import html

import streamlit as st

from database import db

AVATARS = {"fox": "🦊", "panda": "🐼", "rocket": "🚀", "moon": "🌙", "owl": "🦉"}

AVATAR_CSS = """
<style>
.st-key-avatar {position: fixed; top: 0.6rem; right: 1.2rem; z-index: 999990;
    width: auto !important; display: flex !important; flex-direction: row !important;
    align-items: center; gap: 0.7rem;}
.st-key-avatar > div {width: auto !important; flex: 0 0 auto !important;}
.st-key-avatar .avatar-name {display: block; max-width: 12rem; overflow: hidden;
    text-overflow: ellipsis; white-space: nowrap; font-weight: 600; font-size: 1rem;
    color: #E8EEF9;}
.st-key-avatar [data-testid="stMarkdownContainer"] p {margin: 0;}
.st-key-avatar button {position: relative; width: 3rem !important;
    height: 3rem !important; min-height: 3rem !important; padding: 0 !important;
    border-radius: 50%; overflow: hidden;
    background: linear-gradient(135deg, #1B2A55, #2D2A66);
    border: 2px solid #A9C7FF; transition: transform 0.2s;}
.st-key-avatar button:hover {transform: scale(1.1);}
.st-key-avatar button > * {visibility: hidden !important;}
.st-key-avatar button::after {content: "__EMOJI__"; position: absolute; inset: 0;
    display: flex; align-items: center; justify-content: center;
    font-size: 1.5rem; line-height: 1;}
</style>
"""


def pick_default():
    if "student_id" not in st.session_state:
        students = db.list_students()
        if students:
            st.session_state.student_id = students[0]["id"]


def remember_choice():
    st.session_state.student_id = st.session_state.picker


def remember_avatar():
    db.set_avatar(st.session_state.student_id, st.session_state.avatar_choice)


def remember_limit():
    db.set_daily_limit(st.session_state.student_id, st.session_state.limit_choice)


def create_form(key):
    with st.form(key, clear_on_submit=True):
        name = st.text_input("Name")
        course = st.text_input("Course")
        avatar = st.radio("Profile picture", list(AVATARS),
                          format_func=AVATARS.get, horizontal=True,
                          key=key + "_avatar")
        submitted = st.form_submit_button("Create profile", type="primary")
    if submitted:
        if name.strip() and course.strip():
            new_id = db.add_student(name.strip(), course.strip())
            db.set_avatar(new_id, avatar)
            st.session_state.student_id = new_id
            st.rerun()
        else:
            st.error("Enter both name and course")


def show_welcome():
    _, middle, _ = st.columns([1, 4, 1])
    with middle:
        st.title("🎓 Student Learning Assistant")
        st.markdown(
            "Your AI study partner. Add your notes, then:\n"
            "- 📝 get clear **study notes** written from them\n"
            "- 💬 **ask questions** and get answers from your own material\n"
            "- 🎯 take **quizzes** that find your weak topics\n"
            "- 📅 get a **study plan** that fits your deadlines and daily limit")
        st.subheader("Create your profile to get started")
        create_form("welcome_form")


def show_bubble():
    students = {s["id"]: s for s in db.list_students()}
    current = students[st.session_state.student_id]
    avatar = current.get("avatar")
    if avatar not in AVATARS:
        avatar = "fox"
    st.markdown(AVATAR_CSS.replace("__EMOJI__", AVATARS[avatar]),
                unsafe_allow_html=True)
    with st.container(key="avatar"):
        st.markdown(
            f"<span class='avatar-name'>{html.escape(current['name'])}</span>",
            unsafe_allow_html=True,
        )
        with st.popover(AVATARS[avatar]):
            st.markdown(f"**{current['name']}**  \n{current['course']}")
            st.session_state.avatar_choice = avatar
            st.radio("Profile picture", list(AVATARS), format_func=AVATARS.get,
                     horizontal=True, key="avatar_choice", on_change=remember_avatar)
            st.session_state.limit_choice = min(
                240, max(25, current.get("daily_limit") or 120))
            st.number_input(
                "Daily study limit (minutes)", min_value=25, max_value=240, step=5,
                key="limit_choice", on_change=remember_limit,
                help="You get a break reminder when you reach this. It never blocks you.")
            st.session_state.picker = st.session_state.student_id
            st.selectbox(
                "Switch profile",
                list(students),
                format_func=lambda i: f"{students[i]['name']} (ID {i})",
                key="picker",
                on_change=remember_choice,
            )
            st.divider()
            st.caption("New profile")
            create_form("bubble_form")