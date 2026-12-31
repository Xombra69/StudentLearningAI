"""Notes, chat, quizzes and the next activity."""
from fastapi import APIRouter, Response

from app.agents import recommendation_agent
from app.api.subjects import find
from app.core.errors import NotFound, RuleError
from app.core.identity import Student
from app.database import db
from app.schemas import (Advice, ChatMessage, ChatQuestion, Highlights, Job, NextActivity,
                         Note, NoteCreate, NotesRequest, NoteSummary, Quiz, QuizAnswers,
                         QuizRequest, QuizResult, RecordId, TopicsRequest, UnfinishedQuiz)
from app.services import jobs, material, progress, quizzes

router = APIRouter()


def check_subject(student, subject_id):
    if subject_id is not None:
        find(student, subject_id)


def check_material(student, subject_id=None):
    if not material.file_names(student["id"], subject_id):
        raise RuleError("Add study material to your library first.")


# ---- Next activity ----

@router.post("/next-activity", response_model=Job, status_code=202, tags=["Profile and today"])
def next_activity(student: Student, free: NextActivity):
    """What should I do now? The result has an explanation, mistakes or a quiz."""
    return jobs.create(student["id"], "next-activity", free.model_dump())


@router.get("/progress/advice", response_model=Advice, tags=["Progress"])
def advice(student: Student, subject_id: RecordId | None = None):
    """What to do next, from quiz results. Quick, and does not use AI writing."""
    check_subject(student, subject_id)
    with db.transaction():
        return recommendation_agent.recommend(
            student["id"], progress.overview(student["id"], subject_id)["analysis"])


@router.post("/subjects/{subject_id}/suggest-topics", response_model=Job, status_code=202,
             tags=["Subjects"])
def suggest_topics(student: Student, subject_id: RecordId, request: TopicsRequest):
    """Read the subject's material and list its main topics, for an exam plan."""
    find(student, subject_id)
    check_material(student, subject_id)
    return jobs.create(student["id"], "topics", {"subject_id": subject_id,
                                                 "count": request.count})


# ---- Notes ----

def find_note(student, note_id):
    note = db.get_note(student["id"], note_id)
    if note is None:
        raise NotFound("Note")
    return note


@router.post("/notes/generate", response_model=Job, status_code=202, tags=["Notes"])
def generate_notes(student: Student, request: NotesRequest):
    """Write notes from the library. They are not saved until you send them to POST /notes."""
    check_subject(student, request.subject_id)
    check_material(student, request.subject_id)
    if not set(request.files) <= set(material.file_names(student["id"], request.subject_id)):
        raise NotFound("File")
    return jobs.create(student["id"], "notes", request.model_dump())


@router.get("/notes", response_model=list[NoteSummary], tags=["Notes"])
def list_notes(student: Student):
    return db.get_notes(student["id"])


@router.post("/notes", response_model=Note, status_code=201, tags=["Notes"])
def save_note(student: Student, note: NoteCreate):
    check_subject(student, note.subject_id)
    return find_note(student, material.save_notes(student["id"], note.title, note.content,
                                                  note.subject_id))


@router.get("/notes/{note_id}", response_model=Note, tags=["Notes"])
def read_note(student: Student, note_id: RecordId):
    return find_note(student, note_id)


@router.put("/notes/{note_id}/highlights", response_model=Note, tags=["Notes"])
def save_highlights(student: Student, note_id: RecordId, marks: Highlights):
    """Replace all highlights of a note."""
    if not db.set_highlights(student["id"], note_id, [m.model_dump() for m in marks.highlights]):
        raise NotFound("Note")
    return find_note(student, note_id)


@router.delete("/notes/{note_id}", status_code=204, tags=["Notes"])
def delete_note(student: Student, note_id: RecordId):
    if not db.delete_note(student["id"], note_id):
        raise NotFound("Note")
    return Response(status_code=204)


# ---- Chat ----

@router.get("/chat", response_model=list[ChatMessage], tags=["Chat"])
def read_chat(student: Student):
    """The latest 200 messages, oldest first."""
    return db.get_interactions(student["id"])[-200:]


@router.post("/chat", response_model=Job, status_code=202, tags=["Chat"])
def ask(student: Student, question: ChatQuestion):
    """Ask about your own material. The question and answer are then added to the chat."""
    check_subject(student, question.subject_id)
    return jobs.create(student["id"], "chat", question.model_dump())


# ---- Quizzes ----

@router.post("/quizzes", response_model=Job, status_code=202, tags=["Quizzes"])
def generate_quiz(student: Student, request: QuizRequest):
    check_subject(student, request.subject_id)
    check_material(student, request.subject_id)
    return jobs.create(student["id"], "quiz", request.model_dump())


@router.get("/quizzes/unfinished", response_model=list[UnfinishedQuiz], tags=["Quizzes"])
def unfinished_quizzes(student: Student):
    return quizzes.unfinished(student["id"])


@router.get("/quizzes/history", response_model=list[QuizResult], tags=["Quizzes"])
def quiz_history(student: Student):
    return [{**quiz, "id": quiz["id"] and quiz["id"].hex}
            for quiz in db.get_quiz_history(student["id"], with_id=True)]


@router.get("/quizzes/{quiz_id}", response_model=Quiz, tags=["Quizzes"])
def read_quiz(student: Student, quiz_id: str):
    """Correct answers appear in review only after the quiz is submitted."""
    return quizzes.get(student["id"], quiz_id)


@router.post("/quizzes/{quiz_id}/submit", response_model=Quiz, tags=["Quizzes"])
def submit_quiz(student: Student, quiz_id: str, sent: QuizAnswers):
    """Send one answer per question, or null for a question you skipped."""
    return quizzes.submit(student["id"], quiz_id, sent.answers)
