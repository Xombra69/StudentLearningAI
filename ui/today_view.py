import uuid

import streamlit as st

from coordinator import coordinator


def show():
    st.header("What should I do now?")
    student_id = st.session_state.get("student_id")
    if student_id is None:
        st.warning("Create or select a student on the Profile page first.")
        return

    minutes = st.number_input("Minutes I have now", 5, 240, 30)
    if not st.button("Plan my next activity"):
        return

    with st.spinner("Agents are working..."):
        decision = coordinator.plan(student_id, int(minutes))
        try:
            output = coordinator.run(student_id, decision)
        except Exception as error:
            st.error(f"Activity could not be prepared. Try again. ({error})")
            return

    if decision["break_notice"]:
        st.warning(decision["break_notice"])
    title = decision["action"]
    if decision["topic"]:
        title += f": {decision['topic']}"
    st.subheader(title)
    st.write(decision["reason"])
    for m in output.get("mistakes", []):
        st.write(f"- {m['question']} **Answer: {m['correct_answer']}**")
    if "answer" in output:
        st.markdown(output["answer"])
    if output.get("quiz"):
        st.session_state.quiz = {
            "id": uuid.uuid4().hex, "student": student_id,
            "topic": decision["topic"], "questions": output["quiz"],
            "answers": None, "asked": len(output["quiz"]),
        }
        st.success("Your quiz is ready. Open the Quiz page.")
    elif decision["action"] == "Practice":
        st.info("Open the Quiz page and choose a topic.")
    with st.expander("How the agents decided"):
        for line in decision["log"]:
            st.write(line)