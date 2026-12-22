import streamlit as st

from agents import performance_agent, recommendation_agent

LEVEL_COLORS = {"Weak": "red", "Developing": "orange", "Strong": "green"}


def go(page_name, prefill_key=None, topic=None):
    if prefill_key and topic:
        st.session_state[prefill_key] = topic
    st.switch_page(st.session_state.nav_pages[page_name])


def show_next_step(student_id, result):
    advice = recommendation_agent.recommend(student_id, result)
    title = advice["action"]
    topic = advice["topic"]
    if topic:
        title += f": {topic}"
    with st.container(border=True):
        st.subheader("What to do next")
        st.markdown(f"**{title}**  \n{advice['reason']}")
        if advice["source"]:
            st.caption("Closest study material: " + advice["source"])
        row = st.container(horizontal=True)
        if topic:
            if row.button("📝 Review notes on this topic", type="primary"):
                go("Notes", "notes_prefill", topic)
            if row.button("🎯 Take a quiz on this topic"):
                go("Quiz", "quiz_prefill", topic)
        elif row.button("🎯 Open Quiz", type="primary"):
            go("Quiz")


def show():
    st.header(":material/trending_up: My Progress")
    st.caption("How you are doing in each topic, based on your quiz results.")
    student_id = st.session_state.student_id

    result = performance_agent.analyse(student_id)
    topics = result["topics"]
    correct = sum(t["correct"] for t in topics)
    total = sum(t["total"] for t in topics)
    a, b, c = st.columns(3)
    a.metric("Average score", f"{round(100 * correct / total)}%" if total else "–",
             border=True)
    b.metric("Topics tested", len(topics), border=True)
    c.metric("Questions asked in chat", result["questions_asked"], border=True)
    if not topics:
        st.info("Take a quiz to see your progress.")
        if st.button("🎯 Open Quiz", type="primary"):
            go("Quiz")
        return

    show_next_step(student_id, result)

    st.subheader("Topics")
    st.caption("Weakest first. Below 60% is Weak, 75% and above is Strong.")
    for t in topics:
        with st.container(border=True):
            color = LEVEL_COLORS[t["level"]]
            st.markdown(f"**{t['topic']}** &nbsp; :{color}-badge[{t['level']}]")
            st.progress(t["percent"] / 100,
                        text=f"{t['percent']}% · {t['correct']} of {t['total']} correct")

    if result["recurring"]:
        st.warning("Recurring mistakes in: " + ", ".join(result["recurring"]), icon="🔁")
    if result["revise"]:
        st.subheader("Revise these")
        for question in result["revise"]:
            st.markdown("- " + question)
