from datetime import datetime

import streamlit as st

from agents import recommendation_agent
from services import progress, subjects as subject_rules
from ui import planner_view

LEVEL_COLORS = {"Weak": "red", "Developing": "orange", "Strong": "green"}
SESSION_BADGES = {"done": ":green-badge[Done]", "planned": ":gray-badge[Planned]",
                  "missed": ":red-badge[Missed]"}


def go(page_name, prefill_key=None, topic=None, subject_id=None):
    if prefill_key and topic:
        st.session_state[prefill_key] = topic
        if subject_id:
            st.session_state[prefill_key + "_subject"] = subject_id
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
                go("Notes", "notes_prefill", topic, result.get("subject_id"))
            if row.button("🎯 Take a quiz on this topic"):
                go("Quiz", "quiz_prefill", topic, result.get("subject_id"))
        elif row.button("🎯 Open Quiz", type="primary"):
            go("Quiz")


def show_topics(topics, attempts_by_topic):
    st.subheader("Topics")
    st.caption("Weakest first. Below 60% is Weak, 75% and above is Strong.")
    for t in topics:
        with st.container(border=True):
            color = LEVEL_COLORS[t["level"]]
            st.markdown(f"**{t['topic']}** &nbsp; :{color}-badge[{t['level']}]")
            st.progress(t["percent"] / 100,
                        text=f"{t['percent']}% · {t['correct']} of {t['total']} correct")
            attempts = attempts_by_topic[t["topic"]]
            with st.expander(f"Quiz scores ({len(attempts)})"):
                st.dataframe(
                    [{"Taken": a["taken_at"][:16],
                      "Score": f"{a['score']} / {a['total']}",
                      "Result": a["score"] / a["total"]} for a in attempts],
                    hide_index=True,
                    column_config={"Result": st.column_config.ProgressColumn(
                        "Result", format="percent", min_value=0, max_value=1)})


def show_plan(student_id, subject_id=None):
    plan = progress.study_plan(student_id, subject_id)
    if not plan["tasks"]:
        return
    st.subheader("Study plan progress")
    st.caption(f"{plan['sessions_done']} of {plan['sessions']} planned sessions done")
    for task in plan["tasks"]:
        sessions = task["sessions"]
        with st.container(border=True):
            badge = (":green-badge[Done]" if task["finished"]
                     else planner_view.due_badge(task["deadline"]))
            st.markdown(f"**{task['title']}** &nbsp; {badge}")
            st.progress(task["fraction"],
                        text=f"{task['done_minutes']} of {task['minutes']} min studied "
                             f"· {task['sessions_done']} of {len(sessions)} sessions done")
            if sessions:
                with st.expander(f"Sessions ({len(sessions)})"):
                    for s in sessions:
                        begin = datetime.fromisoformat(s["start_time"])
                        label = f" · {s['topic']}" if s.get("topic") else ""
                        st.markdown(f"{begin:%d %b, %H:%M} · {s['minutes']} min{label} "
                                    f"&nbsp; {SESSION_BADGES[s['state']]}")


def show():
    st.header(":material/trending_up: My Progress")
    st.caption("How you are doing in each topic and in your study plan.")
    student_id = st.session_state.student_id

    subjects = subject_rules.names(student_id)
    if st.session_state.get("progress_subject") not in subjects:
        st.session_state.pop("progress_subject", None)       # all subjects
    if subjects:
        subject_id = st.selectbox(
            "Subject", [None, *subjects], key="progress_subject",
            format_func=lambda i: "All subjects" if i is None else subjects[i])
    else:
        subject_id = None

    info = progress.overview(student_id, subject_id)
    result, average = info["analysis"], info["average"]
    topics = result["topics"]
    a, b, c = st.columns(3)
    a.metric("Average score", f"{average}%" if average is not None else "–",
             border=True)
    b.metric("Topics tested", len(topics), border=True)
    c.metric("Questions asked in chat", result["questions_asked"], border=True)

    if topics:
        show_next_step(student_id, result)
        show_topics(topics, info["attempts"])
    else:
        st.info("Take a quiz to see your topic progress.")
        if st.button("🎯 Open Quiz", type="primary"):
            go("Quiz")

    show_plan(student_id, subject_id)

    if result["recurring"]:
        st.warning("Recurring mistakes in: " + ", ".join(result["recurring"]), icon="🔁")
    if result["revise"]:
        st.subheader("Revise these")
        for question in result["revise"]:
            st.markdown("- " + question)
