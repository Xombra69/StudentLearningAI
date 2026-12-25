from database import db
from rag import retriever


def closest_source(student_id, topic, subject_id=None):
    found = retriever.search(student_id, topic, top_k=1, subject_id=subject_id)
    return found[0]["source"] if found else None


def recommend(student_id, analysis, find_source=None):
    if find_source is None:
        def find_source(topic):
            return closest_source(student_id, topic, analysis.get("subject_id"))

    topics = analysis["topics"]  # weakest first
    if not topics:
        return {"action": "Practice", "topic": None, "source": None,
                "reason": "Take your first quiz so I can assess you."}

    weakest = topics[0]
    name = weakest["topic"]
    if weakest["level"] == "Strong":
        return {"action": "Progression", "topic": None, "source": None,
                "reason": "All tested topics are strong. Start a new topic."}

    # Quiz history is newest first
    latest = next(q for q in db.get_quiz_history(student_id)
                  if q["topic"].casefold() == name.casefold())

    if latest["score"] / latest["total"] >= 0.75:
        action, reason = "Practice", "Your latest score improved. Confirm it with another quiz."
    elif weakest["level"] == "Developing":
        action, reason = "Practice", "You are close. Take another quiz."
    elif name in analysis["recurring"]:
        action, reason = "Revision", "You keep making mistakes here. Review them first."
    else:
        action, reason = "Explanation", "This topic is weak. Ask the Chat page to explain it."

    return {"action": action, "topic": name, "reason": reason,
            "source": find_source(name)}
