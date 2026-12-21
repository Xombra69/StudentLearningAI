import json

from database import db


def level(percent):
    if percent < 60:
        return "Weak"
    return "Strong" if percent >= 75 else "Developing"


def analyse(student_id):
    topics = {}
    for quiz in db.get_quiz_history(student_id):
        key = quiz["topic"].casefold()
        item = topics.setdefault(key, {"topic": quiz["topic"], "correct": 0, "total": 0})
        item["correct"] += quiz["score"]
        item["total"] += quiz["total"]
    for item in topics.values():
        item["percent"] = round(100 * item["correct"] / item["total"])
        item["level"] = level(item["percent"])

    mistakes = db.get_mistakes(student_id)
    quizzes_with_mistakes = {}
    for m in mistakes:
        quizzes_with_mistakes.setdefault(m["topic"].casefold(), set()).add(m["quiz_id"])

    result = {
        "topics": sorted(topics.values(), key=lambda t: t["percent"]),
        # Recurring: mistakes in the same topic in two or more quizzes
        "recurring": [topics[k]["topic"] for k, ids in quizzes_with_mistakes.items()
                      if len(ids) >= 2],
        "revise": [m["question"] for m in mistakes
                   if topics[m["topic"].casefold()]["level"] != "Strong"][:5],
        "questions_asked": sum(i["role"] == "user"
                               for i in db.get_interactions(student_id)),
    }
    db.save_analysis(student_id, json.dumps(result))
    return result