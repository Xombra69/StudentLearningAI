from datetime import date, datetime, time

import streamlit as st

from agents import performance_agent, subject_planner
from database import db
from rag import library
from utils import clock

STATUS_BADGES = {
    "Not started": ":gray-badge[Not started]",
    "Studied": ":blue-badge[Studied]",
    "Quizzed": ":orange-badge[Quizzed]",
    "Mastered": ":green-badge[Mastered]",
}


def exam_badge(exam_date):
    if not exam_date:
        return ":gray-badge[No exam date]"
    days = (date.fromisoformat(exam_date) - clock.today()).days
    if days < 0:
        return ":gray-badge[Exam passed]"
    if days == 0:
        return ":red-badge[Exam today]"
    color = "red" if days <= 7 else "orange" if days <= 21 else "green"
    return f":{color}-badge[Exam in {days} day{'s' * (days != 1)}]"


def quiz_topic(topic, subject_id):
    st.session_state["quiz_prefill"] = topic
    st.session_state["quiz_prefill_subject"] = subject_id
    st.switch_page(st.session_state.nav_pages["Quiz"])


def show_mastery(info, subject_id):
    for number, t in enumerate(info["topics"]):
        left, middle, right = st.columns([5, 3, 2], vertical_alignment="center")
        score = f" · quiz {t['percent']}%" if t["percent"] is not None else ""
        left.markdown(f"**{t['topic']}**  \n:gray[{t['task']}{score}]")
        middle.markdown(STATUS_BADGES[t["status"]])
        if t["status"] != "Mastered" and right.button(
                "Quiz", icon=":material/quiz:", key=f"mq-{subject_id}-{number}"):
            quiz_topic(t["topic"], subject_id)


def show_exam(subject):
    current = date.fromisoformat(subject["exam_date"]) if subject["exam_date"] else None
    picked = st.date_input("Exam date", value=current, key=f"exam-{subject['id']}")
    save, clear = st.columns(2)
    if save.button("Save date", key=f"save-{subject['id']}") and picked:
        db.set_exam_date(subject["id"], picked.isoformat())
        st.rerun()
    if clear.button("Clear date", key=f"clear-{subject['id']}"):
        db.set_exam_date(subject["id"], None)
        st.session_state.pop(f"exam-{subject['id']}", None)
        st.rerun()


def show_plan(student_id, subject):
    """Suggest topics from the subject's notes, let the student edit them, then plan."""
    sid = subject["id"]
    for kind, text in st.session_state.pop(f"plan-flash-{sid}", []):
        getattr(st, kind)(text)
    if not library.files_of(student_id, sid):
        st.info("Add study material to this subject on the Library page first.")
        return

    st.write("I read your notes, list the topics, and spread them over the weeks "
             "before the exam, with the last days kept for revision.")
    current = date.fromisoformat(subject["exam_date"]) if subject["exam_date"] else None
    a, b, c = st.columns(3)
    exam = a.date_input("Exam date", value=current, key=f"plan-exam-{sid}")
    count = b.slider("Number of topics", 4, 15, 8, key=f"plan-count-{sid}")
    minutes = c.selectbox("Time per topic (minutes)", [25, 50, 75, 100], index=1,
                          key=f"plan-minutes-{sid}")
    start = st.time_input("Start at", time(18, 0), key=f"plan-start-{sid}")

    topics_key = f"plan-topics-{sid}"
    if st.button("✨ Suggest topics", key=f"plan-suggest-{sid}"):
        try:
            with st.spinner("Reading your notes..."):
                suggested = subject_planner.syllabus_for(student_id, subject, count)
        except Exception as error:
            st.error(f"Could not read your notes. Try again. ({error})")
            return
        if not suggested:
            st.warning("No topics could be found in this subject's notes.")
            return
        st.session_state[topics_key] = "\n".join(suggested)

    if topics_key not in st.session_state:
        return
    text = st.text_area("Topics, one per line. Edit, remove or add your own.",
                        key=topics_key, height=220)
    if st.button("Create plan", type="primary", key=f"plan-create-{sid}"):
        if exam is None:
            st.error("Choose your exam date first.")
            return
        limit = db.get_student(student_id).get("daily_limit") or 120
        try:
            with st.spinner("Building your plan..."):
                result = subject_planner.create_plan(
                    student_id, subject, text.splitlines(), exam, minutes, start, limit)
        except ValueError as error:
            st.error(str(error))
            return
        flash = [("success", f"Plan created: {result['tasks']} tasks and "
                             f"{result['sessions']} sessions. See them on the Planner page.")]
        if result["removed"]:
            flash.append(("info", f"Replaced {result['removed']} tasks from your earlier plan."))
        if result["skipped"]:
            flash.append(("info", f"{result['skipped']} topics were already in progress and "
                                  "were kept as they are."))
        if result["total"] > result["capacity"]:
            flash.append(("warning", f"This plan needs {result['total']} minutes but you can "
                                     f"study about {result['capacity']} before the exam at "
                                     "your daily limit. Choose fewer topics or less time "
                                     "per topic."))
        for name, left in result["unscheduled"].items():
            flash.append(("warning", f"{name}: {left} minutes do not fit in the next two "
                                     "weeks. They will be planned when you rebuild the "
                                     "schedule on the Planner page."))
        st.session_state[f"plan-flash-{sid}"] = flash
        st.session_state.pop(topics_key, None)
        st.rerun()


def show_subject(student_id, subject):
    info = performance_agent.subject_summary(student_id, subject["id"])
    files = len(library.files_of(student_id, subject["id"]))
    with st.container(border=True):
        left, right = st.columns([3, 2], vertical_alignment="center")
        left.subheader(subject["name"])
        right.markdown(exam_badge(subject["exam_date"]))

        a, b, c, d = st.columns(4)
        a.metric("Files", files, border=True)
        b.metric("Topics mastered", f"{info['mastered']} / {info['total']}", border=True)
        c.metric("Quiz average",
                 f"{info['quiz_average']}%" if info["quiz_average"] is not None else "–",
                 border=True)
        nxt = info["next_session"]
        d.metric("Next session",
                 f"{datetime.fromisoformat(nxt):%a %d %b, %H:%M}" if nxt else "–",
                 border=True)

        if info["total"]:
            st.progress(info["mastered"] / info["total"],
                        text=f"{round(100 * info['mastered'] / info['total'])}% "
                             "of your study plan mastered")
        else:
            st.caption("No study plan yet. Add a task for this subject on the "
                       "Planner page and build your schedule.")
        if info["topics"]:
            with st.expander(f"Topic mastery ({info['total']})"):
                show_mastery(info, subject["id"])
        with st.expander("Plan this subject"):
            show_plan(student_id, subject)
        with st.expander("Exam date"):
            show_exam(subject)


def show():
    st.header(":material/category: My Subjects")
    st.caption("Your whole study plan, subject by subject: topics, mastery and exams.")
    student_id = st.session_state.student_id
    subjects = db.list_subjects(student_id)
    if not subjects:
        st.info("You have no subjects yet. Create one on the Library page.")
        library_page = st.session_state.get("nav_pages", {}).get("Library")
        if library_page is not None:
            st.page_link(library_page, label="Go to Library",
                         icon=":material/arrow_forward:")
        return
    st.caption("A topic moves from Not started to Studied (a session is done), then "
               "Quizzed, then Mastered once your quiz results on it average 75% or more.")
    for subject in subjects:
        show_subject(student_id, subject)
