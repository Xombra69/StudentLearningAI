import uuid

import streamlit as st

from agents import quiz_agent
from database import db


def verdict(percent):
    if percent >= 75:
        return "🎉 Great work!"
    return "💪 Nearly there." if percent >= 60 else "📚 Keep practising. Review the answers below."


def show_review(questions, answers):
    score, _ = quiz_agent.evaluate(questions, answers)
    percent = round(100 * score / len(questions))
    left, right = st.columns([1, 3], vertical_alignment="center")
    left.metric("Your score", f"{score} / {len(questions)}", f"{percent}%",
                delta_color="off", delta_arrow="off", border=True)
    right.subheader(verdict(percent))
    for n, (q, given) in enumerate(zip(questions, answers), start=1):
        right = given == q["answer"]
        with st.expander(f"{'✅' if right else '❌'} Q{n}. {q['question']}",
                         expanded=not right):
            if not right:
                st.markdown(f"Your answer: {given or 'Not answered'}")
            st.markdown(f"**Correct answer:** {q['answer']}")
            st.caption(q["explanation"])


def show_history(history):
    st.subheader("Quiz history")
    rows = [{"Topic": h["topic"], "Score": f"{h['score']} / {h['total']}",
             "Result": h["score"] / h["total"], "Taken": h["taken_at"][:16]}
            for h in history]
    st.dataframe(rows, hide_index=True, column_config={
        "Result": st.column_config.ProgressColumn(
            "Result", format="percent", min_value=0, max_value=1)})


def show():
    st.header(":material/quiz: Quiz")
    st.caption("Questions are written only from your Library, and never repeat ones "
               "you have already answered.")
    student_id = st.session_state.student_id

    prefill = st.session_state.pop("quiz_prefill", None)
    if prefill:
        st.session_state["quiz_topic"] = prefill
    subjects = {s["id"]: s["name"] for s in db.list_subjects(student_id)}
    subject_prefill = st.session_state.pop("quiz_prefill_subject", None)
    if subject_prefill in subjects:
        st.session_state["quiz_subject"] = subject_prefill
    if st.session_state.get("quiz_subject") not in subjects:
        st.session_state.pop("quiz_subject", None)       # all subjects
    left, middle, right = st.columns([3, 2, 2], vertical_alignment="bottom")
    topic = left.text_input("Topic", placeholder="e.g. Semantic Web", key="quiz_topic")
    subject_id = middle.selectbox(
        "Subject", [None, *subjects], key="quiz_subject",
        format_func=lambda i: "All subjects" if i is None else subjects[i])
    count = right.segmented_control("Number of questions", [5, 10, 15], default=5,
                                    required=True, key="quiz_count")

    if st.button("✨ Generate quiz", type="primary") or prefill:
        if not topic.strip():
            st.error("Enter a topic first.")
            return
        try:
            with st.spinner(f"Writing {count} questions..."):
                questions = quiz_agent.generate_quiz(
                    topic.strip(), count, student_id, subject_id)
        except Exception as error:
            st.error(f"Could not create a quiz. Try again. ({error})")
            return
        if not questions:
            st.warning("No questions could be made. Try another topic.")
            return
        st.session_state.quiz = {
            "id": uuid.uuid4().hex, "student": student_id, "topic": topic.strip(),
            "questions": questions, "answers": None, "asked": count,
            "subject": subject_id,
        }

    quiz = st.session_state.get("quiz")
    if quiz and quiz["student"] == student_id:
        questions = quiz["questions"]
        st.subheader(quiz["topic"])
        if len(questions) < quiz["asked"]:
            st.info(f"Only {len(questions)} new questions could be made from your "
                    "notes on this topic. Add more material on the Library page "
                    "for more.")
        with st.form(quiz["id"], border=False):
            answers = []
            for n, q in enumerate(questions, start=1):
                with st.container(border=True):
                    answers.append(st.radio(f"**{n}. {q['question']}**", q["options"],
                                            index=None, key=f"{quiz['id']}_{n}"))
            submitted = st.form_submit_button(
                "Submit answers", type="primary", disabled=quiz["answers"] is not None
            )
        if submitted and quiz["answers"] is None:
            quiz_agent.submit(student_id, quiz["topic"], questions, answers,
                              quiz.get("subject"))
            quiz["answers"] = answers
            st.rerun()

        if quiz["answers"] is not None:
            show_review(questions, quiz["answers"])

    history = db.get_quiz_history(student_id)
    if history:
        show_history(history)
