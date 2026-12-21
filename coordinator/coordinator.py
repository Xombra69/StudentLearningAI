from datetime import datetime

from agents import (performance_agent, quiz_agent, recommendation_agent,
                    retrieval_agent, time_agent)
from database import db


def plan(student_id, minutes_free, now=None,
         find_source=recommendation_agent.closest_source):
    now = now or datetime.now()
    analysis = performance_agent.analyse(student_id)
    advice = recommendation_agent.recommend(student_id, analysis, find_source)
    sessions = db.get_sessions(student_id)
    studied = sum(s["minutes"] for s in sessions if s["status"] == "done"
                  and s["start_time"][:10] == now.date().isoformat())
    reminders = time_agent.reminders(db.get_tasks(student_id), sessions, now)

    action, reason = advice["action"], advice["reason"]
    if studied >= time_agent.MAX_DAILY:
        action, reason = "Break", "You reached today's study limit. Rest now."
    elif action == "Practice" and advice["topic"] and minutes_free < 10:
        action, reason = "Revision", "Little time today, so review your mistakes."

    log = [
        f"Performance Agent: analysed {len(analysis['topics'])} topic(s)",
        f"Recommendation Agent: suggested {advice['action']}",
        f"Time Agent: {studied} minutes studied, {len(reminders)} reminder(s)",
        f"Coordinator: chose {action}",
    ]
    return {"action": action, "topic": advice["topic"], "reason": reason,
            "questions": 3 if minutes_free < 20 else 5,
            "reminders": reminders, "log": log}


def run(student_id, decision):
    """Ask the right agent to carry out the chosen activity."""
    action, topic = decision["action"], decision["topic"]
    if action == "Explanation":
        return retrieval_agent.answer(f"Explain {topic}")
    if action == "Practice" and topic:
        return {"quiz": quiz_agent.generate_quiz(topic, decision["questions"])}
    if action == "Revision":
        mistakes = [m for m in db.get_mistakes(student_id)
                    if m["topic"].casefold() == topic.casefold()][:3]
        result = retrieval_agent.answer(
            "Explain: " + " ".join(m["question"] for m in mistakes))
        result["mistakes"] = mistakes
        return result
    return {}