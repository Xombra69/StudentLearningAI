import streamlit as st

from database import db


def remember_choice():
    st.session_state.student_id = st.session_state.picker


def show():
    st.header("Student Profile")

    with st.form("new_student", clear_on_submit=True):
        name = st.text_input("Name")
        course = st.text_input("Course")
        submitted = st.form_submit_button("Create profile")

    if submitted:
        if name.strip() and course.strip():
            st.session_state.student_id = db.add_student(name.strip(), course.strip())
            st.success("Profile created")
        else:
            st.error("Enter both name and course")

    students = {s["id"]: s for s in db.list_students()}
    if students:
        if "student_id" not in st.session_state:
            st.session_state.student_id = next(iter(students))
        st.session_state.picker = st.session_state.student_id
        st.selectbox(
            "Active student",
            list(students),
            format_func=lambda i: f"{students[i]['name']} (ID {i})",
            key="picker",
            on_change=remember_choice,
        )