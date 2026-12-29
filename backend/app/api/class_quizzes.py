"""Class quizzes: made by faculty, taken once by the students of the course."""
import shutil
import uuid
from typing import Annotated

from fastapi import APIRouter, Form, Response

from app import config
from app.core.errors import RuleError
from app.core.identity import Faculty, Student
from app.rag import library
from app.schemas import (ClassQuiz, ClassQuizCreate, ClassQuizMaterial, ClassQuizSave,
                         ClassQuizTimes, Job, Publish, QuizAnswers, RecordId, TaughtQuiz)
from app.services import class_quizzes, jobs

router = APIRouter(tags=["Class quizzes"])


@router.post("/teaching/courses/{course_id}/quizzes", response_model=TaughtQuiz, status_code=201)
def add_quiz(faculty: Faculty, course_id: RecordId, new: ClassQuizCreate):
    """An empty draft, to write the questions yourself."""
    return class_quizzes.create(faculty["id"], course_id, new.topic)


@router.post("/teaching/courses/{course_id}/quizzes/generate", response_model=Job, status_code=202)
def generate_quiz(faculty: Faculty, course_id: RecordId,
                  sent: Annotated[ClassQuizMaterial, Form()]):
    """Write a draft with AI from one file or from pasted text. The result has its quiz_id."""
    class_quizzes.check_course(faculty["id"], course_id)
    if sent.file is not None and sent.file.filename:
        kind, data = library.kind_of(sent.file.filename), sent.file.file.read(library.MAX_FILE + 1)
        if kind not in library.TYPES:
            raise RuleError("Use a PDF, Word, text or Markdown file.")
        if len(data) > library.MAX_FILE:
            raise RuleError("The file is larger than 10 MB.")
    else:
        kind, data = "txt", sent.text.strip().encode()
    if not data:
        raise RuleError("Choose a file or paste some text first.")
    job_id = uuid.uuid4().hex
    folder = config.UPLOAD_DIR / job_id
    folder.mkdir(parents=True)
    try:
        (folder / "1").write_bytes(data)
        return jobs.create(faculty["id"], "class-quiz", {
            "course_id": course_id, "topic": sent.topic, "count": sent.count, "kind": kind},
            job_id=job_id)
    except Exception:
        shutil.rmtree(folder, ignore_errors=True)
        raise


@router.get("/teaching/quizzes/{quiz_id}", response_model=TaughtQuiz)
def read_quiz(faculty: Faculty, quiz_id: str):
    """With correct answers, and the score of each student who handed in."""
    return class_quizzes.details(faculty["id"], quiz_id)


@router.put("/teaching/quizzes/{quiz_id}", response_model=TaughtQuiz)
def save_quiz(faculty: Faculty, quiz_id: str, sent: ClassQuizSave):
    """Replaces the topic and all questions. Works only for a draft."""
    return class_quizzes.save(faculty["id"], quiz_id, **sent.model_dump())


@router.delete("/teaching/quizzes/{quiz_id}", status_code=204)
def delete_quiz(faculty: Faculty, quiz_id: str):
    """Works only while nobody has handed in."""
    class_quizzes.delete(faculty["id"], quiz_id)
    return Response(status_code=204)


@router.post("/teaching/quizzes/{quiz_id}/open", response_model=TaughtQuiz)
def open_quiz(faculty: Faculty, quiz_id: str, times: ClassQuizTimes):
    """Let students take it, at once or from opens_at. Also changes the times later."""
    return class_quizzes.open_to_class(faculty["id"], quiz_id, **times.model_dump())


@router.post("/teaching/quizzes/{quiz_id}/close", response_model=TaughtQuiz)
def close_quiz(faculty: Faculty, quiz_id: str):
    return class_quizzes.close(faculty["id"], quiz_id)


@router.post("/teaching/quizzes/{quiz_id}/draft", response_model=TaughtQuiz)
def back_to_draft(faculty: Faculty, quiz_id: str):
    """Works only while nobody has handed in."""
    return class_quizzes.back_to_draft(faculty["id"], quiz_id)


@router.post("/teaching/quizzes/{quiz_id}/publish", response_model=TaughtQuiz)
def publish_results(faculty: Faculty, quiz_id: str, sent: Publish):
    return class_quizzes.release(faculty["id"], quiz_id, sent.published)


@router.get("/class-quizzes/{quiz_id}", response_model=ClassQuiz)
def read_class_quiz(student: Student, quiz_id: str):
    """Questions while the quiz is open, and the review once results are released."""
    return class_quizzes.for_student(student["id"], quiz_id)


@router.post("/class-quizzes/{quiz_id}/submit", response_model=ClassQuiz)
def submit_class_quiz(student: Student, quiz_id: str, sent: QuizAnswers):
    """Send one answer per question, or null for a question you skipped. Works once."""
    return class_quizzes.submit(student["id"], quiz_id, sent.answers)
