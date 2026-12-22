import streamlit as st

from agents import performance_agent, recommendation_agent


def go(page_name, prefill_key=None, topic=None):
    if prefill_key and topic:
        st.session_state[prefill_key] = topic
    st.switch_page(st.session_state.nav_pages[page_name])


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
    topic = advice["topic"]
    if topic:
        title += f": {topic}"
    st.info(f"**{title}**\n\n{advice['reason']}")
    if advice["source"]:
        st.caption("Closest study material: " + advice["source"])

    left, right = st.columns(2)
    if topic:
        if left.button("📝 Review notes on this topic", type="primary"):
            go("Notes", "notes_prefill", topic)
        if right.button("🎯 Take a quiz on this topic"):
            go("Quiz", "quiz_prefill", topic)
    elif right.button("🎯 Open Quiz", type="primary"):
        go("Quiz")