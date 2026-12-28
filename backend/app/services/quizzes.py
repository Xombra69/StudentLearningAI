import json
import uuid

from app.agents import quiz_agent
from app.core.errors import NotFound, RuleError
from app.database import db
from app.utils import clock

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
    questions = [{"question": str(q["question"]), "options": [str(o) for o in q["options"]],
                  "answer": str(q["answer"]), "explanation": str(q["explanation"])}
                 for q in questions]
    quiz_id = uuid.uuid4().hex
    with db.get_connection() as conn:
        conn.execute(
            "INSERT INTO quizzes (id, student_id, subject_id, topic, asked, questions, "
            "created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (quiz_id, student_id, subject_id, topic.strip(), asked, json.dumps(questions),
             clock.now().isoformat(timespec="seconds")))
    return quiz_id


def get(student_id, quiz_id):
    """A quiz. Correct answers are included only after it has been submitted."""
    with db.get_connection() as conn:
        row = conn.execute("SELECT * FROM quizzes WHERE id = ? AND student_id = ?",
                           (quiz_id, student_id)).fetchone()
    if row is None:
        raise NotFound("Quiz")
    questions = json.loads(row["questions"])
    submitted = row["submitted_at"] is not None
    return {"id": row["id"], "topic": row["topic"], "subject_id": row["subject_id"],
            "asked": row["asked"], "submitted": submitted,
            "questions": [{"question": q["question"], "options": q["options"]}
                          for q in questions],
            "review": review(questions, json.loads(row["answers"])) if submitted else None}


def unfinished(student_id):
    """Quizzes that were made but not submitted, newest first."""
    with db.get_connection() as conn:
        rows = conn.execute(
            "SELECT id, topic, subject_id, questions, created_at FROM quizzes "
            "WHERE student_id = ? AND submitted_at IS NULL ORDER BY created_at DESC LIMIT 20",
            (student_id,)).fetchall()
    return [{**dict(r), "questions": len(json.loads(r["questions"]))} for r in rows]


def submit(student_id, quiz_id, answers):
    """Score a quiz once. answers has one option, or None, for each question."""
    with db.transaction():
        with db.get_connection() as conn:
            row = conn.execute("SELECT * FROM quizzes WHERE id = ? AND student_id = ?",
                               (quiz_id, student_id)).fetchone()
            if row is None:
                raise NotFound("Quiz")
            questions = json.loads(row["questions"])
            if len(answers) != len(questions):
                raise RuleError(f"This quiz has {len(questions)} questions.")
            if any(a is not None and a not in q["options"]
                   for q, a in zip(questions, answers)):
                raise RuleError("Choose one of the options given.")
            saved = conn.execute(
                "UPDATE quizzes SET answers = ?, submitted_at = ? "
                "WHERE id = ? AND submitted_at IS NULL",
                (json.dumps(answers), clock.now().isoformat(timespec="seconds"), quiz_id))
            if not saved.rowcount:
                raise RuleError("You have already submitted this quiz.")
            quiz_agent.submit(student_id, row["topic"], questions, answers, row["subject_id"])
    return get(student_id, quiz_id)
