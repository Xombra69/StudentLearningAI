"""Class quizzes. Faculty write or generate a draft, check it and open it. Students hand it in
once, and see their score and the answers when faculty release the results.

The database scores the quiz, keeps the answers from students until then, and allows changes to
the questions only in a draft."""
import json
import shutil
from datetime import datetime

from psycopg.errors import CheckViolation, ForeignKeyViolation, InsufficientPrivilege, UniqueViolation

from app import config
from app.agents import quiz_agent
from app.core.errors import NotFound, RuleError
from app.database import db
from app.rag import ingest
from app.services import quizzes
from app.services.teaching import QUIZ_STATE, _one, _rows
from app.utils import clock


def _find(conn, quiz_id, lock=""):
    return _one(conn, "Quiz", f"""
        SELECT id, course_id, topic, opens_at, closes_at, {QUIZ_STATE} AS state
        FROM app.quizzes q WHERE id = %s AND kind = 'class' {lock}""", (db.as_uuid(quiz_id),))


def _questions(conn, quiz_id):
    return _rows(conn, """
        SELECT q.question, q.options, k.answer, k.explanation FROM app.quiz_questions q
        JOIN app.quiz_answer_keys k ON k.question_id = q.id
        WHERE q.quiz_id = %s ORDER BY q.position""", (quiz_id,))


# ---- Faculty ----

def _details(conn, quiz_id):
    quiz = _find(conn, quiz_id)
    right = {r["position"]: r["n"] for r in conn.execute("""
        SELECT w.position, count(*) FILTER (WHERE w.is_correct) AS n FROM app.attempt_answers w
        JOIN app.quiz_attempts a ON a.id = w.attempt_id WHERE a.quiz_id = %s
        GROUP BY w.position""", (quiz["id"],))}
    students = _rows(conn, """
        SELECT u.id, u.name, p.roll_number, a.score, a.submitted_at AS handed_in_at
        FROM app.enrolments e JOIN app.users u ON u.id = e.student_id
        LEFT JOIN app.student_profiles p ON p.user_id = u.id
        LEFT JOIN app.quiz_attempts a ON a.student_id = u.id AND a.quiz_id = %s
        WHERE e.course_id = %s AND (u.active OR a.id IS NOT NULL)
        ORDER BY p.roll_number NULLS LAST, lower(u.name), u.id""", (quiz["id"], quiz["course_id"]))
    return {**quiz, "id": quiz["id"].hex, "students": students,
            "questions": [{**q, "right": right.get(n, 0)}
                          for n, q in enumerate(_questions(conn, quiz["id"]), start=1)]}


def details(faculty_id, quiz_id):
    with db.get_connection(faculty_id) as conn:
        return _details(conn, quiz_id)


def check_course(faculty_id, course_id):
    with db.get_connection(faculty_id) as conn:
        _one(conn, "Subject", "SELECT id FROM app.courses WHERE id = %s", (course_id,))


def create(faculty_id, course_id, topic, questions=()):
    """A new draft. Students cannot see it."""
    with db.transaction():
        check_course(faculty_id, course_id)
        with db.get_connection(faculty_id) as conn:
            quiz_id = conn.execute(
                "INSERT INTO app.quizzes (institution_id, kind, owner_id, course_id, topic, asked, "
                "status) VALUES (app.my_institution(), 'class', %s, %s, %s, %s, 'draft') RETURNING id",
                (faculty_id, course_id, topic, max(1, len(questions)))).fetchone()["id"]
            db.add_questions(faculty_id, quiz_id, questions)
            return _details(conn, quiz_id.hex)


def generate(faculty_id, job_id, params, progress):
    """A job: write a draft from the file or text that was put aside for it."""
    folder = config.UPLOAD_DIR / job_id
    if not folder.exists():
        raise RuleError("The server restarted before it could read your material. Send it again.")
    try:
        try:
            pages = ingest.read_pages(params["kind"], (folder / "1").read_bytes())
        except RuleError as problem:
            raise RuleError(f"The file could not be used: {problem}.") from None
        except Exception:
            raise RuleError("The file could not be read.") from None
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    if not any(pages):
        raise RuleError("No readable text was found. Is it a scanned PDF?")
    course_id, topic = params["course_id"], params["topic"]
    with db.get_connection(faculty_id) as conn:
        avoid = [r["question"] for r in conn.execute("""
            SELECT x.question FROM app.quiz_questions x JOIN app.quizzes q ON q.id = x.quiz_id
            WHERE q.course_id = %s ORDER BY x.id DESC LIMIT 200""", (course_id,))]
    questions = quiz_agent.generate_class_quiz(topic, params["count"], pages, avoid)
    if not questions:
        raise RuleError("No new questions could be made on this topic from your material.")
    return {"quiz_id": create(faculty_id, course_id, topic, quizzes.as_text(questions))["id"]}


def save(faculty_id, quiz_id, topic, questions):
    """Replace a draft's topic and all its questions."""
    for number, q in enumerate(questions, start=1):
        if len(set(q["options"])) < len(q["options"]):
            raise RuleError(f"Question {number} has the same option twice.")
        if q["answer"] not in q["options"]:
            raise RuleError(f"Choose the correct option of question {number}.")
    with db.transaction(), db.get_connection(faculty_id) as conn:
        quiz = _find(conn, quiz_id, "FOR UPDATE")
        if quiz["state"] != "draft":
            raise RuleError("Only a draft can be changed.")
        conn.execute("UPDATE app.quizzes SET topic = %s, asked = %s WHERE id = %s",
                     (topic, max(1, len(questions)), quiz["id"]))
        conn.execute("DELETE FROM app.quiz_questions WHERE quiz_id = %s", (quiz["id"],))
        db.add_questions(faculty_id, quiz["id"], questions)
        return _details(conn, quiz_id)


def open_to_class(faculty_id, quiz_id, opens_at=None, closes_at=None):
    """Also changes the times of an open quiz, or opens a closed one again."""
    opens, closes = (t and db.from_india(t.isoformat()) for t in (opens_at, closes_at))
    now = datetime.now(clock.INDIA)
    if closes and closes <= max(opens or now, now):
        raise RuleError("The closing time must be later than now and than the opening time.")
    with db.get_connection(faculty_id) as conn:
        quiz = _find(conn, quiz_id, "FOR UPDATE")
        if quiz["state"] == "released":
            raise RuleError("Hide the results before you open this quiz again.")
        if not _questions(conn, quiz["id"]):
            raise RuleError("Add at least one question first.")
        conn.execute("UPDATE app.quizzes SET status = 'open', opens_at = %s, closes_at = %s "
                     "WHERE id = %s", (opens, closes, quiz["id"]))
        return _details(conn, quiz_id)


def close(faculty_id, quiz_id):
    with db.get_connection(faculty_id) as conn:
        quiz = _find(conn, quiz_id, "FOR UPDATE")
        if quiz["state"] == "draft":
            raise RuleError("This quiz is still a draft.")
        conn.execute("UPDATE app.quizzes SET status = 'closed' WHERE id = %s", (quiz["id"],))
        return _details(conn, quiz_id)


def back_to_draft(faculty_id, quiz_id):
    try:
        with db.get_connection(faculty_id) as conn:
            quiz = _find(conn, quiz_id, "FOR UPDATE")
            conn.execute("UPDATE app.quizzes SET status = 'draft', results_released = false "
                         "WHERE id = %s", (quiz["id"],))
            return _details(conn, quiz_id)
    except CheckViolation:
        raise RuleError("Someone has already handed in this quiz, so it cannot be changed.") from None


def release(faculty_id, quiz_id, published):
    """Show each student their own score and the answers, or hide them again."""
    with db.get_connection(faculty_id) as conn:
        quiz = _find(conn, quiz_id, "FOR UPDATE")
        if published and quiz["state"] not in ("closed", "released"):
            raise RuleError("Close the quiz first. The results show the correct answers.")
        # A quiz whose time has passed is closed for good here
        conn.execute("UPDATE app.quizzes SET results_released = %s, "
                     "status = CASE WHEN %s THEN 'closed' ELSE status END WHERE id = %s",
                     (published, published, quiz["id"]))
        return _details(conn, quiz_id)


def delete(faculty_id, quiz_id):
    try:
        with db.get_connection(faculty_id) as conn:
            conn.execute("DELETE FROM app.quizzes WHERE id = %s", (_find(conn, quiz_id)["id"],))
    except ForeignKeyViolation:
        raise RuleError("Someone has already handed in this quiz, so it stays.") from None


# ---- Students ----

def for_student(student_id, quiz_id):
    """Questions only while there is something to hand in, and answers only after the release."""
    with db.get_connection(student_id) as conn:
        quiz = _find(conn, quiz_id)
        more = _one(conn, "Quiz", """
            SELECT c.code || ' · ' || c.name AS course, app.handed_in_at(%s) AS handed_in_at
            FROM app.courses c WHERE c.id = %s""", (quiz["id"], quiz["course_id"]))
        questions, review = [], None
        if more["handed_in_at"] and quiz["state"] == "released":
            given = [r["given_answer"] for r in conn.execute("""
                SELECT w.given_answer FROM app.attempt_answers w
                JOIN app.quiz_attempts a ON a.id = w.attempt_id
                WHERE a.quiz_id = %s AND a.student_id = %s ORDER BY w.position""",
                                                             (quiz["id"], student_id))]
            review = quizzes.review(_questions(conn, quiz["id"]), given)
        elif not more["handed_in_at"] and quiz["state"] == "open":
            questions = _rows(conn, "SELECT question, options FROM app.quiz_questions "
                                   "WHERE quiz_id = %s ORDER BY position", (quiz["id"],))
    return {**quiz, **more, "id": quiz["id"].hex, "questions": questions, "review": review}


def submit(student_id, quiz_id, answers):
    """One option, or None, for each question. Works once."""
    try:
        with db.get_connection(student_id) as conn:
            quiz = _find(conn, quiz_id)
            conn.execute("SELECT app.submit_class_quiz(%s, %s::jsonb)",
                         (quiz["id"], json.dumps(answers)))
    except UniqueViolation:
        raise RuleError("You have already handed in this quiz.") from None
    except InsufficientPrivilege:
        raise RuleError("This quiz is not open now, so your answers were not handed in.") from None
    except CheckViolation:
        raise RuleError("These answers do not fit the questions. Refresh the page.") from None
    return for_student(student_id, quiz_id)
