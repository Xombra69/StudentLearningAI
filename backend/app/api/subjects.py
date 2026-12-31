from fastapi import APIRouter

from app.agents import performance_agent
from app.core.errors import NotFound
from app.core.identity import Student
from app.database import db
from app.schemas import (PlanCreate, PlanResult, RecordId, Subject, SubjectCreate,
                         SubjectDetail, SubjectUpdate)
from app.services import planner, subjects

router = APIRouter(prefix="/subjects", tags=["Subjects"])


def find(student, subject_id):
    subject = db.get_subject(student["id"], subject_id)
    if subject is None:
        raise NotFound("Subject")
    return subject


def describe(student, subject):
    with db.transaction():
        info = performance_agent.subject_summary(student["id"], subject["id"])
    return {**subject, "exam": subjects.exam_status(subject["exam_date"]),
            "topics_total": info["total"], "topics_mastered": info["mastered"],
            "quizzes": info["quizzes"], "quiz_average": info["quiz_average"],
            "pending_tasks": info["pending_tasks"], "next_session": info["next_session"],
            "topics": info["topics"]}


@router.get("", response_model=list[Subject])
def list_subjects(student: Student):
    with db.transaction():
        return [describe(student, s) for s in db.list_subjects(student["id"])]


@router.post("", response_model=SubjectDetail, status_code=201)
def create_subject(student: Student, new: SubjectCreate):
    return describe(student, find(student, subjects.create(student["id"], new.name)))


@router.get("/{subject_id}", response_model=SubjectDetail)
def read_subject(student: Student, subject_id: RecordId):
    """One subject, with the mastery of every topic in its plan."""
    return describe(student, find(student, subject_id))


@router.patch("/{subject_id}", response_model=SubjectDetail)
def change_subject(student: Student, subject_id: RecordId, change: SubjectUpdate):
    find(student, subject_id)
    with db.transaction():
        if change.name is not None:
            subjects.rename(student["id"], subject_id, change.name)
        if "exam_date" in change.model_fields_set:
            db.set_exam_date(student["id"], subject_id,
                             change.exam_date.isoformat() if change.exam_date else None)
        if "course_id" in change.model_fields_set:
            subjects.share(student["id"], subject_id, change.course_id)
    return describe(student, find(student, subject_id))


@router.post("/{subject_id}/plan", response_model=PlanResult, status_code=201)
def plan_subject(student: Student, subject_id: RecordId, plan: PlanCreate):
    """Replace the subject's study plan. If this fails, the old plan is kept."""
    result = planner.plan_subject(student["id"], find(student, subject_id), plan.topics,
                                  plan.exam_date, plan.minutes_per_topic, plan.start_time)
    return {**result, "messages": [{"kind": kind, "text": text}
                                   for kind, text in planner.plan_messages(result)]}
