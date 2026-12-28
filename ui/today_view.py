import uuid

import streamlit as st

from coordinator import coordinator
from database import db
from services import progress
from utils import clock

ICONS = {"Practice": "🎯", "Revision": "🔁", "Explanation": "💡", "Progression": "🚀"}


def greeting(hour):
    if hour < 12:
        return "Good morning"
    return "Good afternoon" if hour < 17 else "Good evening"


def show_stats(student_id, now):
    stats = progress.today_stats(student_id, now)
    average = f"{stats['average']}%" if stats["average"] is not None else "–"

    a, b, c, d = st.columns(4)
    a.metric("Studied today", f"{stats['studied']} min", border=True,
             help=f"Your daily limit is {stats['limit']} minutes")
    b.metric("Tasks due soon", stats["due_soon"], border=True, help="Due in the next 2 days")
    c.metric("Quizzes taken", stats["quizzes"], border=True)
    d.metric("Average score", average, border=True)


def show():
    student_id = st.session_state.student_id
    student = db.get_student(student_id)
    now = clock.now()
    st.header(f"{greeting(now.hour)}, {student['name'].split()[0]} 👋")
    st.caption("Tell me how much time you have and the agents will pick your best next step.")
    show_stats(student_id, now)

    with st.container(border=True):
        st.subheader("What should I do now?")
        minutes = st.segmented_control(
            "Time I have now", [5, 15, 30, 45, 60, 90, 120], default=30,
            required=True, format_func=lambda m: f"{m} min")
        if not st.button("✨ Plan my next activity", type="primary"):
            return

    with st.spinner("Agents are working..."):
        try:
            decision = coordinator.plan(student_id, int(minutes))
            output = coordinator.run(student_id, decision)
        except Exception as error:
            st.error(f"Activity could not be prepared. Try again. ({error})")
            return

    if decision["break_notice"]:
        st.warning(decision["break_notice"], icon="☕")
    quiz_page = st.session_state.nav_pages["Quiz"]
    with st.container(border=True):
        title = f"{ICONS.get(decision['action'], '📌')} {decision['action']}"
        if decision["topic"]:
            title += f": {decision['topic']}"
        st.subheader(title)
        if decision.get("subject"):
            st.markdown(f":blue-badge[{decision['subject']}]")
        st.write(decision["reason"])
        for m in output.get("mistakes", []):
            st.markdown(f"- {m['question']} **Answer: {m['correct_answer']}**")
        if "answer" in output:
            st.markdown(output["answer"])
        if output.get("quiz"):
            st.session_state.quiz = {
                "id": uuid.uuid4().hex, "student": student_id,
                "topic": decision["topic"], "questions": output["quiz"],
                "answers": None, "asked": len(output["quiz"]),
                "subject": decision.get("subject_id"),
            }
            st.page_link(quiz_page, label="Your quiz is ready. Start it now",
                         icon=":material/arrow_forward:")
        elif decision["action"] in ("Practice", "Progression"):
            st.page_link(quiz_page, label="Open the Quiz page and choose a topic",
                         icon=":material/arrow_forward:")
    with st.expander("How the agents decided"):
        for line in decision["log"]:
            st.write(line)
