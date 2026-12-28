import uuid
from datetime import date

import streamlit as st

from agents import time_agent
from coordinator import coordinator
from database import db
from utils import clock

ICONS = {"Practice": "🎯", "Revision": "🔁", "Explanation": "💡", "Progression": "🚀"}


def greeting(hour):
    if hour < 12:
        return "Good morning"
    return "Good afternoon" if hour < 17 else "Good evening"


def show_stats(student_id, student, now):
    limit = student.get("daily_limit") or coordinator.DEFAULT_LIMIT
    studied = time_agent.minutes_today(db.get_sessions(student_id), now)
    due_soon = sum((date.fromisoformat(t["deadline"]) - now.date()).days <= 2
                   for t in db.get_tasks(student_id))
    history = db.get_quiz_history(student_id)
    total = sum(q["total"] for q in history)
    average = f"{round(100 * sum(q['score'] for q in history) / total)}%" if total else "–"

    a, b, c, d = st.columns(4)
    a.metric("Studied today", f"{studied} min", border=True,
             help=f"Your daily limit is {limit} minutes")
    b.metric("Tasks due soon", due_soon, border=True, help="Due in the next 2 days")
    c.metric("Quizzes taken", len(history), border=True)
    d.metric("Average score", average, border=True)


def show():
    student_id = st.session_state.student_id
    student = db.get_student(student_id)
    now = clock.now()
    st.header(f"{greeting(now.hour)}, {student['name'].split()[0]} 👋")
    st.caption("Tell me how much time you have and the agents will pick your best next step.")
    show_stats(student_id, student, now)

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
