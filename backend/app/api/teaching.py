"""Marks, assignments and attendance: entered by faculty, seen by students."""
from datetime import date
from typing import Annotated

from fastapi import APIRouter, File, Form, Response, UploadFile

from app.core.identity import Faculty, Person, Student
from app.schemas import (AssignmentInput, AssignmentUpload, AttendanceDay, AttendanceSave, CourseName,
                         Deadline, ExamRegister, FacultyDashboard, Grade, HandInRegister, HandInsSave,
                         MarksSave, MyCourse, Publish, RecordId, SharedStudy, TaughtCourse)
from app.services import faculty_dashboard, hand_ins, marks_file, teaching

router = APIRouter(tags=["Teaching"])


@router.get("/my-courses", response_model=list[MyCourse])
def my_courses(student: Student):
    """A student's own courses, exams, assignments and published results."""
    return teaching.my_courses(student["id"])


@router.post("/assignments/{assignment_id}/files", response_model=list[MyCourse])
def hand_in(student: Student, assignment_id: RecordId, files: Annotated[list[UploadFile], File()]):
    """Up to 10 photos, PDF or Word files, together 25 MB. Until the deadline, sending again
    replaces them."""
    hand_ins.hand_in(student["id"], assignment_id, _read(files))
    return teaching.my_courses(student["id"])


def _read(files):
    # One byte more than allowed is enough to notice a file that is too large
    return [(f.filename or "", f.file.read(hand_ins.MAX_FILE + 1))
            for f in files[:hand_ins.MOST_FILES + 1]]


@router.get("/hand-in-files/{file_id}", response_class=Response)
def read_file(person: Person, file_id: str):
    """For the student who handed it in and the faculty of that course."""
    return _answer(*hand_ins.read(person["id"], file_id))


@router.get("/question-files/{file_id}", response_class=Response)
def read_question_file(person: Person, file_id: str):
    """For the students and the faculty of that course."""
    return _answer(*hand_ins.read(person["id"], file_id, "assignment_files"))


def _answer(record, data):
    return Response(data, media_type=hand_ins.TYPES[record["kind"]],
                    headers={"Content-Disposition": "attachment"})


@router.get("/teaching/dashboard", response_model=FacultyDashboard)
def dashboard(faculty: Faculty):
    """What waits for the teacher, over all their subjects."""
    return faculty_dashboard.read(faculty["id"])


@router.get("/teaching/courses", response_model=list[CourseName])
def list_courses(faculty: Faculty):
    return teaching.courses(faculty["id"])


@router.get("/teaching/courses/{course_id}", response_model=TaughtCourse)
def read_course(faculty: Faculty, course_id: RecordId):
    return teaching.course(faculty["id"], course_id)


@router.get("/teaching/courses/{course_id}/marks-file", response_class=Response)
def read_marks_file(faculty: Faculty, course_id: RecordId):
    """An Excel file with all marks and the attendance, also what is not published."""
    return Response(marks_file.make(faculty["id"], course_id),
                    media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": "attachment"})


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


@router.post("/teaching/courses/{course_id}/assignments/upload", response_model=TaughtCourse,
             status_code=201)
def upload_assignment(faculty: Faculty, course_id: RecordId,
                      new: Annotated[AssignmentUpload, Form()]):
    """The same with up to 10 question files, together 25 MB."""
    details = new.model_dump(exclude={"files"})
    return teaching.add_assignment(faculty["id"], course_id, **details, files=_read(new.files))


@router.post("/teaching/assignments/{assignment_id}/files", response_model=TaughtCourse)
def add_question_files(faculty: Faculty, assignment_id: RecordId,
                       files: Annotated[list[UploadFile], File()]):
    return teaching.add_question_files(faculty["id"], assignment_id, _read(files))


@router.delete("/teaching/question-files/{file_id}", response_model=TaughtCourse)
def delete_question_file(faculty: Faculty, file_id: str):
    return teaching.delete_question_file(faculty["id"], file_id)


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


@router.put("/teaching/assignments/{assignment_id}/students/{student_id}", response_model=HandInRegister)
def grade(faculty: Faculty, assignment_id: RecordId, student_id: RecordId, sent: Grade):
    """Everything about one student's work at once: all of it is saved, or nothing."""
    details = sent.model_dump()
    return teaching.grade(faculty["id"], assignment_id, student_id, files=details.pop("files"),
                          published=details.pop("published"), entry=details)


@router.post("/teaching/assignments/{assignment_id}/extend", response_model=TaughtCourse)
def extend_deadline(faculty: Faculty, assignment_id: RecordId, sent: Deadline):
    return teaching.extend_deadline(faculty["id"], assignment_id, sent.due_at)


@router.post("/teaching/assignments/{assignment_id}/publish", response_model=HandInRegister)
def publish_hand_ins(faculty: Faculty, assignment_id: RecordId, sent: Publish):
    return teaching.publish_hand_ins(faculty["id"], assignment_id, sent.published)
