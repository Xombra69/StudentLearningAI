import uuid

import streamlit as st

from agents import quiz_agent
from database import db


def show():
    st.header("Quiz")
    student_id = st.session_state.get("student_id")
    if student_id is None:
        st.warning("Create or select a student on the Profile page first.")
        return

    topic = st.text_input("Topic", placeholder="Semantic Web")
    if st.button("Generate quiz") and topic.strip():
        try:
            with st.spinner("Writing questions..."):
                questions = quiz_agent.generate_quiz(topic.strip())
        except Exception as error:
            st.error(f"Could not create a quiz. Try again. ({error})")
            return
        if not questions:
            st.warning("No questions could be made. Try another topic.")
            return
        st.session_state.quiz = {
            "id": uuid.uuid4().hex, "student": student_id,
            "topic": topic.strip(), "questions": questions, "answers": None,
        }

    quiz = st.session_state.get("quiz")
    if quiz and quiz["student"] == student_id:
        questions = quiz["questions"]
        with st.form(quiz["id"]):
            answers = [
                st.radio(f"{n}. {q['question']}", q["options"], index=None,
                         key=f"{quiz['id']}_{n}")
                for n, q in enumerate(questions, start=1)
            ]
            submitted = st.form_submit_button(
                "Submit", disabled=quiz["answers"] is not None
            )
        if submitted and quiz["answers"] is None:
            quiz_agent.submit(student_id, quiz["topic"], questions, answers)
            quiz["answers"] = answers
            st.rerun()

        if quiz["answers"] is not None:
            score, _ = quiz_agent.evaluate(questions, quiz["answers"])
            st.success(f"Score: {score} / {len(questions)}")
            for n, (q, given) in enumerate(zip(questions, quiz["answers"]), start=1):
                if given != q["answer"]:
                    st.error(f"Q{n}: correct answer is {q['answer']}")
                    st.write(q["explanation"])

    history = db.get_quiz_history(student_id)
    if history:
        st.subheader("Quiz history")
        st.dataframe(history)