import streamlit as st

from agents import retrieval_agent
from database import db


def show():
    st.header(":material/chat: Ask your notes")
    st.caption("Answers come only from the material in your Library.")
    student_id = st.session_state.student_id

    subjects = {s["id"]: s["name"] for s in db.list_subjects(student_id)}
    if st.session_state.get("chat_subject") not in subjects:
        st.session_state.pop("chat_subject", None)       # all subjects
    left, right = st.columns([3, 2], vertical_alignment="bottom")
    subject_id = left.selectbox(
        "Subject", [None, *subjects], key="chat_subject",
        format_func=lambda i: "All subjects" if i is None else subjects[i])
    style = right.segmented_control(
        "Answer style", ["Brief", "Detailed"], default="Detailed", required=True,
        key="chat_style", help="Detailed answers explain step by step with examples.")

    history = db.get_interactions(student_id)
    if not history:
        with st.chat_message("assistant"):
            st.markdown("Hi! Ask me anything about your study material, for example "
                        "*What is RDF?* or *Explain SPARQL queries*.")
    for item in history:
        with st.chat_message(item["role"]):
            st.markdown(item["message"])

    question = st.chat_input("Ask a question about your notes")
    if question:
        with st.chat_message("user"):
            st.markdown(question)
        with st.spinner("Searching your notes..."):
            result = retrieval_agent.answer(
                student_id, question, detailed=style == "Detailed", subject_id=subject_id)
        reply = result["answer"]
        if result["sources"]:
            reply += "\n\n*Material searched: " + ", ".join(result["sources"]) + "*"
        with st.chat_message("assistant"):
            st.markdown(reply)
        db.add_interaction(student_id, "user", question)
        db.add_interaction(student_id, "assistant", reply)
