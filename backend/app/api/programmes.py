"""Courses that students register for, and their subjects."""
from fastapi import APIRouter, Response

from app.core.identity import Admin, Student
from app.schemas import (CourseInput, CoursePeople, OfferedProgramme, Programme, ProgrammeDetail,
                         ProgrammeInput, ProgrammeStudentsAdded, RecordId, Register)
from app.services import programmes

router = APIRouter(tags=["Registration"])


@router.get("/registration", response_model=list[OfferedProgramme])
def offered(student: Student):
    return programmes.offered(student["id"])


@router.post("/registration/{programme_id}", response_model=list[OfferedProgramme])
def register(student: Student, programme_id: RecordId, sent: Register):
    """Works while registration is open. Subjects can be added later, but not dropped."""
    return programmes.register(student["id"], programme_id, sent.subjects)


@router.get("/admin/programmes", response_model=list[Programme])
def list_programmes(admin: Admin):
    return programmes.every(admin["id"])


@router.post("/admin/programmes", response_model=ProgrammeDetail, status_code=201)
def add_programme(admin: Admin, new: ProgrammeInput):
    return programmes.create(admin["id"], new.name, new.open)


@router.get("/admin/programmes/{programme_id}", response_model=ProgrammeDetail)
def read_programme(admin: Admin, programme_id: RecordId):
    return programmes.get(admin["id"], programme_id)


@router.put("/admin/programmes/{programme_id}", response_model=ProgrammeDetail)
def change_programme(admin: Admin, programme_id: RecordId, new: ProgrammeInput):
    return programmes.change(admin["id"], programme_id, new.name, new.open)


@router.delete("/admin/programmes/{programme_id}", status_code=204)
def delete_programme(admin: Admin, programme_id: RecordId):
    """Works only while nobody has registered. Its subjects stay."""
    programmes.delete(admin["id"], programme_id)
    return Response(status_code=204)


@router.post("/admin/programmes/{programme_id}/subjects", response_model=ProgrammeDetail,
             status_code=201)
def new_subject(admin: Admin, programme_id: RecordId, new: CourseInput):
    return programmes.new_subject(admin["id"], programme_id, new.code, new.name, new.term)


@router.put("/admin/programmes/{programme_id}/subjects/{course_id}", response_model=ProgrammeDetail)
def add_subject(admin: Admin, programme_id: RecordId, course_id: RecordId):
    """Use a subject that already exists, such as one that two courses share."""
    return programmes.add_subject(admin["id"], programme_id, course_id)


@router.delete("/admin/programmes/{programme_id}/subjects/{course_id}",
               response_model=ProgrammeDetail)
def remove_subject(admin: Admin, programme_id: RecordId, course_id: RecordId):
    return programmes.remove_subject(admin["id"], programme_id, course_id)


@router.post("/admin/programmes/{programme_id}/people", response_model=ProgrammeStudentsAdded)
def add_students(admin: Admin, programme_id: RecordId, people: CoursePeople):
    return programmes.add_students(admin["id"], programme_id, people.emails)


@router.delete("/admin/programmes/{programme_id}/people/{student_id}", response_model=ProgrammeDetail)
def remove_student(admin: Admin, programme_id: RecordId, student_id: RecordId):
    return programmes.remove_student(admin["id"], programme_id, student_id)
