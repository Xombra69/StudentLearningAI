import streamlit as st

from agents import retrieval_agent
from database import db


def show():
    st.header("Ask your notes")
    student_id = st.session_state.get("student_id")
    if student_id is None:
        st.warning("Create or select a student on the Profile page first.")
        return

    for item in db.get_interactions(student_id):
        with st.chat_message(item["role"]):
            st.markdown(item["message"])

    question = st.chat_input("Ask a question")
    if question:
        with st.chat_message("user"):
            st.markdown(question)
        with st.spinner("Searching your notes..."):
            result = retrieval_agent.answer(question)
        reply = result["answer"]
        if result["sources"]:
            reply += "\n\n*Material searched: " + ", ".join(result["sources"]) + "*"
        with st.chat_message("assistant"):
            st.markdown(reply)
        db.add_interaction(student_id, "user", question)
        db.add_interaction(student_id, "assistant", reply)