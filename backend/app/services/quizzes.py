from psycopg.errors import UniqueViolation

from app.agents import quiz_agent
from app.core.errors import NotFound, RuleError
from app.database import db

SIZES = (5, 10, 15)


def verdict(percent):
    if percent >= 75:
        return "🎉 Great work!"
    return "💪 Nearly there." if percent >= 60 else "📚 Keep practising. Review the answers below."


def review(questions, answers):
    """Score, verdict and each question with the answer that was given."""
    score, _ = quiz_agent.evaluate(questions, answers)
    percent = round(100 * score / len(questions))
    return {"score": score, "total": len(questions), "percent": percent,
            "verdict": verdict(percent),
            "questions": [{**q, "given": given, "correct": given == q["answer"]}
                          for q, given in zip(questions, answers)]}


# ---- Quizzes kept on the server, so answers are never sent before submission ----

def create(student_id, topic, count, subject_id=None):
    """Write a new quiz and return its ID."""
    questions = quiz_agent.generate_quiz(topic.strip(), count, student_id, subject_id)
    return store(student_id, topic, count, questions, subject_id)


def store(student_id, topic, asked, questions, subject_id=None):
    if not questions:
        raise RuleError("No questions could be made on this topic from your material. "
                        "Try another topic.")
    return db.add_quiz(student_id, topic.strip(), asked, as_text(questions), subject_id).hex


def as_text(questions):
    """AI sometimes writes numbers where text is expected."""
    return [{"question": str(q["question"]), "options": [str(o) for o in q["options"]],
             "answer": str(q["answer"]), "explanation": str(q["explanation"])}
            for q in questions]


def _find(student_id, quiz_id):
    quiz = db.get_quiz(student_id, quiz_id)
    if quiz is None or not quiz["questions"]:       # results from the first app have none
        raise NotFound("Quiz")
    return quiz


def get(student_id, quiz_id):
    """A quiz. Correct answers are included only after it has been submitted."""
    quiz = _find(student_id, quiz_id)
    submitted = quiz["given"] is not None
    return {"id": quiz["id"].hex, "topic": quiz["topic"], "subject_id": quiz["subject_id"],
            "asked": quiz["asked"], "submitted": submitted,
            "questions": [{"question": q["question"], "options": q["options"]}
                          for q in quiz["questions"]],
            "review": review(quiz["questions"], quiz["given"]) if submitted else None}


def unfinished(student_id):
    """Quizzes that were made but not submitted, newest first."""
    return [{**q, "id": q["id"].hex, "created_at": db.india(q["created_at"])}
            for q in db.unfinished_quizzes(student_id)]


def submit(student_id, quiz_id, answers):
    """Score a quiz once. answers has one option, or None, for each question."""
    quiz = _find(student_id, quiz_id)
    questions = quiz["questions"]
    if quiz["given"] is not None:
        raise RuleError("You have already submitted this quiz.")
    if len(answers) != len(questions):
        raise RuleError(f"This quiz has {len(questions)} questions.")
    if any(a is not None and a not in q["options"] for q, a in zip(questions, answers)):
        raise RuleError("Choose one of the options given.")
    score, _ = quiz_agent.evaluate(questions, answers)
    try:
        db.add_attempt(student_id, quiz["id"], score, len(questions),
                       [(q["question"], a, q["answer"]) for q, a in zip(questions, answers)])
    except UniqueViolation:     # sent twice at the same moment
        raise RuleError("You have already submitted this quiz.") from None
    return get(student_id, quiz_id)
