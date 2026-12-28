from datetime import date

from app.agents import (performance_agent, quiz_agent, recommendation_agent,
                    retrieval_agent, time_agent)
from app.database import db
from app.utils import clock

DEFAULT_LIMIT = 120


def pick_subject(student_id, today):
    """The subject to focus on: nearest exam first, then the least mastered.

    Only subjects with a study plan and topics still to master are considered."""
    best = None
    for subject in db.list_subjects(student_id):
        topics = performance_agent.mastery(student_id, subject["id"])
        left = [t for t in topics if t["status"] != "Mastered"]
        if not left:
            continue
        days = None
        if subject["exam_date"]:
            gap = (date.fromisoformat(subject["exam_date"]) - today).days
            days = gap if gap >= 0 else None
        mastered = 100 * (len(topics) - len(left)) / len(topics)
        key = (days is None, days or 0, mastered)
        if best is None or key < best[0]:
            best = (key, subject, topics, days)
    return best


def mistakes_on(student_id, topic):
    return [m for m in db.get_mistakes(student_id) if m["topic"].casefold() == topic.casefold()]


def plan(student_id, minutes_free, now=None, find_source=None):
    now = now or clock.now()
    focus = pick_subject(student_id, now.date())
    subject = focus[1] if focus else None
    subject_id = subject["id"] if subject else None
    analysis = performance_agent.analyse(student_id, subject_id)
    advice = recommendation_agent.recommend(
        student_id, analysis, find_source, mastery=focus[2] if focus else None)
    sessions = db.get_sessions(student_id)
    limit = db.get_student(student_id).get("daily_limit") or DEFAULT_LIMIT
    studied = time_agent.minutes_today(sessions, now)
    reminders = time_agent.reminders(db.get_tasks(student_id), sessions, now, limit)

    action, reason = advice["action"], advice["reason"]
    if (action == "Practice" and advice["topic"] and minutes_free < 10
            and mistakes_on(student_id, advice["topic"])):
        action, reason = "Revision", "Little time today, so review your mistakes."

    # Over the daily limit: advise a break, but never block the student
    break_notice = None
    if studied >= limit:
        break_notice = (f"You have studied {studied} minutes today and your daily "
                        f"limit is {limit}. A break is a good idea, but you can "
                        "carry on if you want to.")

    if subject is None:
        focus_line = "Coordinator: no subject plan yet, looked at all subjects"
    elif focus[3] is None:
        focus_line = f"Coordinator: focused on {subject['name']} (least mastered)"
    else:
        focus_line = (f"Coordinator: focused on {subject['name']} "
                      f"(exam in {focus[3]} day{'s' * (focus[3] != 1)})")
    log = [
        focus_line,
        f"Performance Agent: analysed {len(analysis['topics'])} topic(s)",
        f"Recommendation Agent: suggested {advice['action']}",
        f"Time Agent: {studied} of {limit} minutes studied today, "
        f"{len(reminders)} reminder(s)",
        f"Coordinator: chose {action}",
    ]
    return {"action": action, "topic": advice["topic"], "reason": reason,
            "subject_id": subject_id, "subject": subject["name"] if subject else None,
            "questions": 3 if minutes_free < 20 else 5,
            "reminders": reminders, "break_notice": break_notice, "log": log}


def run(student_id, decision):
    """Ask the right agent to carry out the chosen activity."""
    action, topic = decision["action"], decision["topic"]
    subject_id = decision.get("subject_id")
    if action in ("Explanation", "Progression") and topic:
        return retrieval_agent.answer(student_id, f"Explain {topic}",
                                      subject_id=subject_id)
    if action == "Practice" and topic:
        return {"quiz": quiz_agent.generate_quiz(
            topic, decision["questions"], student_id=student_id, subject_id=subject_id)}
    if action == "Revision":
        mistakes = mistakes_on(student_id, topic)[:3]
        questions = " ".join(m["question"] for m in mistakes) or topic
        result = retrieval_agent.answer(student_id, f"Explain: {questions}",
                                        subject_id=subject_id)
        result["mistakes"] = mistakes
        return result
    return {}
