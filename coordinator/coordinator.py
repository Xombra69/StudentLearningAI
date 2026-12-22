from datetime import datetime

from agents import (performance_agent, quiz_agent, recommendation_agent,
                    retrieval_agent, time_agent)
from database import db

DEFAULT_LIMIT = 120


def plan(student_id, minutes_free, now=None,
         find_source=recommendation_agent.closest_source):
    now = now or datetime.now()
    analysis = performance_agent.analyse(student_id)
    advice = recommendation_agent.recommend(student_id, analysis, find_source)
    sessions = db.get_sessions(student_id)
    limit = db.get_student(student_id).get("daily_limit") or DEFAULT_LIMIT
    studied = time_agent.minutes_today(sessions, now)
    reminders = time_agent.reminders(db.get_tasks(student_id), sessions, now, limit)

    action, reason = advice["action"], advice["reason"]
    if action == "Practice" and advice["topic"] and minutes_free < 10:
        action, reason = "Revision", "Little time today, so review your mistakes."

    # Over the daily limit: advise a break, but never block the student
    break_notice = None
    if studied >= limit:
        break_notice = (f"You have studied {studied} minutes today and your daily "
                        f"limit is {limit}. A break is a good idea, but you can "
                        "carry on if you want to.")

    log = [
        f"Performance Agent: analysed {len(analysis['topics'])} topic(s)",
        f"Recommendation Agent: suggested {advice['action']}",
        f"Time Agent: {studied} of {limit} minutes studied today, "
        f"{len(reminders)} reminder(s)",
        f"Coordinator: chose {action}",
    ]
    return {"action": action, "topic": advice["topic"], "reason": reason,
            "questions": 3 if minutes_free < 20 else 5,
            "reminders": reminders, "break_notice": break_notice, "log": log}


def run(student_id, decision):
    """Ask the right agent to carry out the chosen activity."""
    action, topic = decision["action"], decision["topic"]
    if action == "Explanation":
        return retrieval_agent.answer(f"Explain {topic}")
    if action == "Practice" and topic:
        return {"quiz": quiz_agent.generate_quiz(
            topic, decision["questions"], student_id=student_id)}
    if action == "Revision":
        mistakes = [m for m in db.get_mistakes(student_id)
                    if m["topic"].casefold() == topic.casefold()][:3]
        result = retrieval_agent.answer(
            "Explain: " + " ".join(m["question"] for m in mistakes))
        result["mistakes"] = mistakes
        return result
    return {}