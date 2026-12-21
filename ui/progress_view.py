import streamlit as st

from agents import performance_agent, recommendation_agent


def show():
    st.header("My Progress")
    student_id = st.session_state.get("student_id")
    if student_id is None:
        st.warning("Create or select a student on the Profile page first.")
        return

    result = performance_agent.analyse(student_id)
    st.metric("Questions asked in chat", result["questions_asked"])
    if not result["topics"]:
        st.info("Take a quiz to see your progress.")
        return

    for t in result["topics"]:
        st.progress(t["percent"] / 100,
                    text=f"{t['topic']}: {t['percent']}% ({t['level']})")
    if result["recurring"]:
        st.warning("Recurring mistakes in: " + ", ".join(result["recurring"]))
    if result["revise"]:
        st.subheader("Revise these")
        for question in result["revise"]:
            st.write("- " + question)
            
    st.subheader("What to do next")
    advice = recommendation_agent.recommend(student_id, result)
    title = advice["action"]
    if advice["topic"]:
        title += f": {advice['topic']}"
    st.info(f"**{title}**\n\n{advice['reason']}")
    if advice["source"]:
        st.caption("Closest study material: " + advice["source"])