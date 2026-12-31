"""Marks, assignments and attendance: entered by faculty, seen by students."""
from datetime import date

from fastapi import APIRouter

from app.core.identity import Faculty, Student
from app.schemas import (AssignmentInput, AttendanceDay, AttendanceSave, CourseName, ExamRegister,
                         HandInRegister, HandInsSave, MarksSave, MyCourse, Publish, RecordId,
                         SharedStudy, TaughtCourse)
from app.services import teaching

router = APIRouter(tags=["Teaching"])


@router.get("/my-courses", response_model=list[MyCourse])
def my_courses(student: Student):
    """A student's own courses, exams, assignments and published results."""
    return teaching.my_courses(student["id"])


@router.get("/teaching/courses", response_model=list[CourseName])
def list_courses(faculty: Faculty):
    return teaching.courses(faculty["id"])


@router.get("/teaching/courses/{course_id}", response_model=TaughtCourse)
def read_course(faculty: Faculty, course_id: RecordId):
    return teaching.course(faculty["id"], course_id)


@router.get("/teaching/courses/{course_id}/practice", response_model=list[SharedStudy])
def read_practice(faculty: Faculty, course_id: RecordId):
    """Only students who chose to share a subject with this course."""
    return teaching.shared_practice(faculty["id"], course_id)


@router.get("/teaching/courses/{course_id}/attendance", response_model=AttendanceDay)
def read_attendance(faculty: Faculty, course_id: RecordId, day: date):
    return teaching.attendance(faculty["id"], course_id, day)


@router.put("/teaching/courses/{course_id}/attendance", response_model=AttendanceDay)
def save_attendance(faculty: Faculty, course_id: RecordId, sent: AttendanceSave):
    """Saves only the students that are sent. They see it at once."""
    return teaching.save_attendance(faculty["id"], course_id, sent.day,
                                    [e.model_dump() for e in sent.entries])


@router.delete("/teaching/courses/{course_id}/attendance", response_model=AttendanceDay)
def delete_attendance(faculty: Faculty, course_id: RecordId, day: date):
    return teaching.delete_attendance(faculty["id"], course_id, day)


@router.get("/teaching/exams/{exam_id}/marks", response_model=ExamRegister)
def read_marks(faculty: Faculty, exam_id: RecordId):
    return teaching.exam_register(faculty["id"], exam_id)


@router.put("/teaching/exams/{exam_id}/marks", response_model=ExamRegister)
def save_marks(faculty: Faculty, exam_id: RecordId, sent: MarksSave):
    """Saves only the students that are sent. New marks stay hidden until published."""
    return teaching.save_marks(faculty["id"], exam_id, [e.model_dump() for e in sent.entries])


@router.post("/teaching/exams/{exam_id}/publish", response_model=ExamRegister)
def publish_marks(faculty: Faculty, exam_id: RecordId, sent: Publish):
    return teaching.publish_marks(faculty["id"], exam_id, sent.published)


@router.post("/teaching/courses/{course_id}/assignments", response_model=TaughtCourse,
             status_code=201)
def add_assignment(faculty: Faculty, course_id: RecordId, new: AssignmentInput):
    return teaching.add_assignment(faculty["id"], course_id, **new.model_dump())


@router.put("/teaching/assignments/{assignment_id}", response_model=TaughtCourse)
def change_assignment(faculty: Faculty, assignment_id: RecordId, new: AssignmentInput):
    return teaching.change_assignment(faculty["id"], assignment_id, **new.model_dump())


@router.delete("/teaching/assignments/{assignment_id}", response_model=TaughtCourse)
def delete_assignment(faculty: Faculty, assignment_id: RecordId):
    """Works only while no hand-ins are recorded."""
    return teaching.delete_assignment(faculty["id"], assignment_id)


@router.get("/teaching/assignments/{assignment_id}/hand-ins", response_model=HandInRegister)
def read_hand_ins(faculty: Faculty, assignment_id: RecordId):
    return teaching.hand_ins(faculty["id"], assignment_id)


@router.put("/teaching/assignments/{assignment_id}/hand-ins", response_model=HandInRegister)
def save_hand_ins(faculty: Faculty, assignment_id: RecordId, sent: HandInsSave):
    return teaching.save_hand_ins(faculty["id"], assignment_id,
                                  [e.model_dump() for e in sent.entries])


@router.post("/teaching/assignments/{assignment_id}/publish", response_model=HandInRegister)
def publish_hand_ins(faculty: Faculty, assignment_id: RecordId, sent: Publish):
    return teaching.publish_hand_ins(faculty["id"], assignment_id, sent.published)
