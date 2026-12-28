"""Courses, enrolment and exams, for administrators."""
from fastapi import APIRouter, Response

from app.core.identity import Admin
from app.schemas import (CourseDetail, CourseInput, CoursePeople, CoursePeopleAdded, CourseRecord,
                         ExamInput, RecordId)
from app.services import courses

router = APIRouter(prefix="/admin", tags=["Courses"])


@router.get("/courses", response_model=list[CourseRecord])
def list_courses(admin: Admin):
    return courses.every(admin["id"])


@router.post("/courses", response_model=CourseDetail, status_code=201)
def add_course(admin: Admin, new: CourseInput):
    return courses.create(admin["id"], new.code, new.name, new.term)


@router.get("/courses/{course_id}", response_model=CourseDetail)
def read_course(admin: Admin, course_id: RecordId):
    return courses.get(admin["id"], course_id)


@router.put("/courses/{course_id}", response_model=CourseDetail)
def change_course(admin: Admin, course_id: RecordId, new: CourseInput):
    return courses.change(admin["id"], course_id, new.code, new.name, new.term)


@router.delete("/courses/{course_id}", status_code=204)
def delete_course(admin: Admin, course_id: RecordId):
    """Works only while the course has no people and no exams."""
    courses.delete(admin["id"], course_id)
    return Response(status_code=204)


@router.post("/courses/{course_id}/people", response_model=CoursePeopleAdded)
def add_people(admin: Admin, course_id: RecordId, people: CoursePeople):
    """Students are enrolled and faculty teach the course. They need an account first."""
    return courses.add_people(admin["id"], course_id, people.emails)


@router.delete("/courses/{course_id}/people/{person_id}", response_model=CourseDetail)
def remove_person(admin: Admin, course_id: RecordId, person_id: RecordId):
    return courses.remove_person(admin["id"], course_id, person_id)


@router.post("/courses/{course_id}/exams", response_model=CourseDetail, status_code=201)
def add_exam(admin: Admin, course_id: RecordId, new: ExamInput):
    return courses.add_exam(admin["id"], course_id, **new.model_dump())


@router.put("/exams/{exam_id}", response_model=CourseDetail)
def change_exam(admin: Admin, exam_id: RecordId, new: ExamInput):
    return courses.change_exam(admin["id"], exam_id, **new.model_dump())


@router.delete("/exams/{exam_id}", response_model=CourseDetail)
def delete_exam(admin: Admin, exam_id: RecordId):
    """Works only while nobody has marks for it."""
    return courses.delete_exam(admin["id"], exam_id)
