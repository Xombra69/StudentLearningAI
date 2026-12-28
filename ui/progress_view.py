from datetime import datetime, timedelta

import streamlit as st

from agents import performance_agent, recommendation_agent
from database import db
from ui import planner_view
from utils import clock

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


def show_topics(topics, history):
    attempts_by_topic = {}
    for quiz in history:
        attempts_by_topic.setdefault(quiz["topic"].casefold(), []).append(quiz)

    st.subheader("Topics")
    st.caption("Weakest first. Below 60% is Weak, 75% and above is Strong.")
    for t in topics:
        with st.container(border=True):
            color = LEVEL_COLORS[t["level"]]
            st.markdown(f"**{t['topic']}** &nbsp; :{color}-badge[{t['level']}]")
            st.progress(t["percent"] / 100,
                        text=f"{t['percent']}% · {t['correct']} of {t['total']} correct")
            attempts = attempts_by_topic.get(t["topic"].casefold(), [])
            with st.expander(f"Quiz scores ({len(attempts)})"):
                st.dataframe(
                    [{"Taken": a["taken_at"][:16],
                      "Score": f"{a['score']} / {a['total']}",
                      "Result": a["score"] / a["total"]} for a in attempts],
                    hide_index=True,
                    column_config={"Result": st.column_config.ProgressColumn(
                        "Result", format="percent", min_value=0, max_value=1)})


def session_state(session, now):
    if session["status"] == "done":
        return "done"
    end = datetime.fromisoformat(session["start_time"]) + timedelta(
        minutes=session["minutes"])
    return "missed" if end < now else "planned"


def show_plan(student_id, subject_id=None):
    tasks = [t for t in db.get_all_tasks(student_id)
             if subject_id is None or t["subject_id"] == subject_id]
    if not tasks:
        return
    now = clock.now()
    task_ids = {t["id"] for t in tasks}
    sessions = [s for s in db.get_sessions(student_id) if s["task_id"] in task_ids]
    by_task = {}
    for s in sessions:
        by_task.setdefault(s["task_id"], []).append(s)

    st.subheader("Study plan progress")
    done_total = sum(s["status"] == "done" for s in sessions)
    st.caption(f"{done_total} of {len(sessions)} planned sessions done")
    for task in tasks:
        mine = by_task.get(task["id"], [])
        finished = task["status"] == "done"
        fraction = 1.0 if finished else min(task["done_minutes"] / task["minutes"], 1.0)
        done_here = sum(s["status"] == "done" for s in mine)
        with st.container(border=True):
            badge = (":green-badge[Done]" if finished
                     else planner_view.due_badge(task["deadline"]))
            st.markdown(f"**{task['title']}** &nbsp; {badge}")
            st.progress(fraction,
                        text=f"{task['done_minutes']} of {task['minutes']} min studied "
                             f"· {done_here} of {len(mine)} sessions done")
            if mine:
                with st.expander(f"Sessions ({len(mine)})"):
                    for s in mine:
                        begin = datetime.fromisoformat(s["start_time"])
                        badge = SESSION_BADGES[session_state(s, now)]
                        label = f" · {s['topic']}" if s.get("topic") else ""
                        st.markdown(f"{begin:%d %b, %H:%M} · {s['minutes']} min{label} "
                                    f"&nbsp; {badge}")


def show():
    st.header(":material/trending_up: My Progress")
    st.caption("How you are doing in each topic and in your study plan.")
    student_id = st.session_state.student_id

    subjects = {s["id"]: s["name"] for s in db.list_subjects(student_id)}
    if st.session_state.get("progress_subject") not in subjects:
        st.session_state.pop("progress_subject", None)       # all subjects
    if subjects:
        subject_id = st.selectbox(
            "Subject", [None, *subjects], key="progress_subject",
            format_func=lambda i: "All subjects" if i is None else subjects[i])
    else:
        subject_id = None

    result = performance_agent.analyse(student_id, subject_id)
    topics = result["topics"]
    correct = sum(t["correct"] for t in topics)
    total = sum(t["total"] for t in topics)
    a, b, c = st.columns(3)
    a.metric("Average score", f"{round(100 * correct / total)}%" if total else "–",
             border=True)
    b.metric("Topics tested", len(topics), border=True)
    c.metric("Questions asked in chat", result["questions_asked"], border=True)

    if topics:
        show_next_step(student_id, result)
        show_topics(topics, [q for q in db.get_quiz_history(student_id)
                             if subject_id is None or q["subject_id"] == subject_id])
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
