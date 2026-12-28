import json
from datetime import datetime, timedelta

from app.database import db
from app.utils import clock

MASTERED = 75


def level(percent):
    if percent < 60:
        return "Weak"
    return "Strong" if percent >= MASTERED else "Developing"


def analyse(student_id, subject_id=None):
    """Topic-wise performance, for all subjects or for one subject."""
    def wanted(row):
        return subject_id is None or row["subject_id"] == subject_id

    topics = {}
    for quiz in filter(wanted, db.get_quiz_history(student_id)):
        key = quiz["topic"].casefold()
        item = topics.setdefault(key, {"topic": quiz["topic"], "correct": 0, "total": 0})
        item["correct"] += quiz["score"]
        item["total"] += quiz["total"]
    for item in topics.values():
        item["percent"] = round(100 * item["correct"] / item["total"])
        item["level"] = level(item["percent"])

    mistakes = [m for m in db.get_mistakes(student_id) if wanted(m)]
    quizzes_with_mistakes = {}
    for m in mistakes:
        quizzes_with_mistakes.setdefault(m["topic"].casefold(), set()).add(m["quiz_id"])

    result = {
        "subject_id": subject_id,
        "topics": sorted(topics.values(), key=lambda t: t["percent"]),
        # Recurring: mistakes in the same topic in two or more quizzes
        "recurring": [topics[k]["topic"] for k, ids in quizzes_with_mistakes.items()
                      if len(ids) >= 2],
        "revise": [m["question"] for m in mistakes
                   if topics[m["topic"].casefold()]["level"] != "Strong"][:5],
        "questions_asked": sum(i["role"] == "user"
                               for i in db.get_interactions(student_id)),
    }
    if subject_id is None:
        db.save_analysis(student_id, json.dumps(result))
    return result


def mastery(student_id, subject_id):
    """Status of every topic in a subject's study plan.

    Not started -> Studied (a session on it is done) -> Quizzed -> Mastered
    (quiz results on it average 75% or more)."""
    tasks = [t for t in db.get_all_tasks(student_id)
             if t["subject_id"] == subject_id and t["source"] != "revision"]
    done = {(s["task_id"], (s.get("topic") or "").casefold())
            for s in db.get_sessions(student_id) if s["status"] == "done"}
    quizzes = db.get_quiz_history(student_id)
    result, seen = [], set()
    for task in tasks:
        for topic in json.loads(task["topics"] or "[]"):
            key = topic.casefold()
            if key in seen:
                continue
            seen.add(key)
            attempts = [q for q in quizzes if q["topic"].casefold() == key]
            percent = (round(100 * sum(q["score"] for q in attempts)
                             / sum(q["total"] for q in attempts)) if attempts else None)
            studied = task["status"] == "done" or (task["id"], key) in done
            if percent is not None and percent >= MASTERED:
                status = "Mastered"
            elif attempts:
                status = "Quizzed"
            elif studied:
                status = "Studied"
            else:
                status = "Not started"
            result.append({"topic": topic, "task": task["title"], "status": status,
                           "percent": percent})
    return result


def subject_summary(student_id, subject_id):
    """Everything the Subjects dashboard shows for one subject."""
    topics = mastery(student_id, subject_id)
    quizzes = [q for q in db.get_quiz_history(student_id) if q["subject_id"] == subject_id]
    now = clock.now()
    upcoming = [s for s in db.get_sessions(student_id)
                if s["status"] == "planned" and s["subject_id"] == subject_id
                and datetime.fromisoformat(s["start_time"])
                + timedelta(minutes=s["minutes"]) >= now]
    total = sum(q["total"] for q in quizzes)
    return {
        "topics": topics,
        "total": len(topics),
        "mastered": sum(t["status"] == "Mastered" for t in topics),
        "quizzes": len(quizzes),
        "quiz_average": round(100 * sum(q["score"] for q in quizzes) / total) if total else None,
        "pending_tasks": sum(1 for t in db.get_tasks(student_id)
                             if t["subject_id"] == subject_id),
        "next_session": upcoming[0]["start_time"] if upcoming else None,
    }
