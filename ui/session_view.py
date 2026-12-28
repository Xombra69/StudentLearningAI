import uuid
from datetime import datetime, timedelta

import streamlit as st

from agents import notes_agent, quiz_agent
from database import db
from rag import library
from ui import notes_view, quiz_view
from utils import clock


def upcoming(student_id):
    """Planned sessions that have not ended yet, soonest first."""
    now = clock.now()
    return [s for s in db.get_sessions(student_id)
            if s["status"] == "planned"
            and datetime.fromisoformat(s["start_time"]) + timedelta(minutes=s["minutes"]) >= now]


def session_topic(session):
    return session.get("topic") or session["title"]


def label(session):
    begin = datetime.fromisoformat(session["start_time"])
    return f"{begin:%a %d %b, %H:%M} · {session['title']} · {session_topic(session)}"


def scope_of(student_id, subject_id):
    """The session's subject, or every subject if that subject has no files."""
    return subject_id if library.list_files(student_id, subject_id) else None


def show_notes(student_id, topic, subject_id=None):
    saved = next((n for n in db.get_notes(student_id)
                  if n["title"].casefold() == topic[:80].casefold()), None)
    cache = st.session_state.setdefault("study_notes", {})
    key = (student_id, topic.casefold())
    content = saved["content"] if saved else cache.get(key)

    if content is None:
        if not library.list_files(student_id):
            st.info("Add study material on the Library page first.")
            st.page_link(st.session_state.nav_pages["Library"], label="Go to Library",
                         icon=":material/arrow_forward:")
            return
        st.write("Notes are written from your Library and focused on this topic.")
        if st.button("✨ Write notes for this topic", type="primary", key="study_write"):
            try:
                with st.spinner("Writing notes..."):
                    content, _ = notes_agent.generate_notes(
                        student_id, None, topic,
                        subject_id=scope_of(student_id, subject_id))
            except Exception as error:
                st.error(f"Could not write the notes. Try again. ({error})")
                return
            if not content:
                st.warning("Your Library has nothing on this topic.")
                return
            cache[key] = content
            st.rerun()
        return

    notes_view.annotated(content, notes_view.note_key(student_id, content))
    if saved:
        st.caption("Saved in your Notes page.")
    elif st.button("💾 Save to my notes", key="study_save"):
        db.save_note(student_id, topic[:80], content)
        st.rerun()


def show_quiz(student_id, topic, subject_id=None):
    store = st.session_state.setdefault("study_quizzes", {})
    key = (student_id, topic.casefold())
    quiz = store.get(key)

    count = st.segmented_control("Number of questions", [5, 10, 15], default=5,
                                 required=True, key="study_count")
    if st.button("✨ Generate quiz", type="primary", key="study_generate"):
        try:
            with st.spinner(f"Writing {count} questions..."):
                questions = quiz_agent.generate_quiz(
                    topic, count, student_id, scope_of(student_id, subject_id))
        except Exception as error:
            st.error(f"Could not create a quiz. Try again. ({error})")
            return
        if not questions:
            st.warning("No questions could be made on this topic from your notes.")
            return
        quiz = store[key] = {"id": uuid.uuid4().hex, "questions": questions,
                             "answers": None, "asked": count}

    if not quiz:
        return
    questions = quiz["questions"]
    if len(questions) < quiz["asked"]:
        st.info(f"Only {len(questions)} new questions could be made from your notes.")
    with st.form(quiz["id"], border=False):
        answers = []
        for n, q in enumerate(questions, start=1):
            with st.container(border=True):
                answers.append(st.radio(f"**{n}. {q['question']}**", q["options"],
                                        index=None, key=f"{quiz['id']}_{n}"))
        submitted = st.form_submit_button(
            "Submit answers", type="primary", disabled=quiz["answers"] is not None)
    if submitted and quiz["answers"] is None:
        quiz_agent.submit(student_id, topic, questions, answers, subject_id)
        quiz["answers"] = answers
        st.rerun()
    if quiz["answers"] is not None:
        quiz_view.show_review(questions, quiz["answers"])


def show():
    st.header(":material/school: Study session")
    st.caption("Notes and a quiz on the topic of a session you planned.")
    student_id = st.session_state.student_id

    sessions = upcoming(student_id)
    if not sessions:
        st.info("No upcoming sessions. Add a task and build your schedule first.")
        st.page_link(st.session_state.nav_pages["Planner"], label="Go to Planner",
                     icon=":material/arrow_forward:")
        return

    by_id = {s["id"]: s for s in sessions}
    if st.session_state.get("study_session") not in by_id:
        st.session_state.pop("study_session", None)
    chosen = st.selectbox("Session", list(by_id), key="study_session",
                          format_func=lambda i: label(by_id[i]))
    session = by_id[chosen]
    topic = session_topic(session)
    begin = datetime.fromisoformat(session["start_time"])

    with st.container(border=True):
        left, right = st.columns([3, 1], vertical_alignment="center")
        left.subheader(topic)
        subject = next((s["name"] for s in db.list_subjects(student_id)
                        if s["id"] == session.get("subject_id")), None)
        left.caption(f"{subject + ' · ' if subject else ''}{session['title']} · "
                     f"{begin:%A %d %b, %H:%M} · {session['minutes']} min")
        if right.button("Mark done", icon=":material/check:", type="primary",
                        key="study_done"):
            db.complete_session(session["id"])
            st.rerun()

    core = topic.removeprefix("Revision: ")   # a revision quiz counts for its topic
    notes_tab, quiz_tab = st.tabs(["📝 Notes", "🎯 Quiz"])
    with notes_tab:
        show_notes(student_id, core, session.get("subject_id"))
    with quiz_tab:
        show_quiz(student_id, core, session.get("subject_id"))
