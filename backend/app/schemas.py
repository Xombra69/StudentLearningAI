"""What the API accepts and returns. Times are India time, without a zone."""
from datetime import date, datetime, time
from typing import Annotated, Literal
from uuid import UUID

from fastapi import UploadFile
from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.services import profiles

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
RecordId = Annotated[int, Field(ge=1, lt=2**63)]
MaxMarks = Annotated[float, Field(gt=0, le=1000, multiple_of=0.5)]
Marks = Annotated[float, Field(ge=0, le=1000, multiple_of=0.25)]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)]
OptionText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
StudyYear = Annotated[int, Field(ge=1, le=10)]


def india_time(moment):
    if moment.tzinfo is not None:
        raise ValueError("Send India time without a zone")
    return moment


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid")       # a misspelt field is an error

    @model_validator(mode="after")
    def no_zero_characters(self):
        """PostgreSQL cannot store them, and nobody types them."""
        for value in self.__dict__.values():
            for text in value if isinstance(value, list) else [value]:
                if isinstance(text, str) and "\0" in text:
                    raise ValueError("The text contains a character that cannot be saved")
        return self


# ---- Requests ----

class ProfileUpdate(Request):
    daily_limit: int | None = Field(None, ge=profiles.MIN_LIMIT, le=profiles.MAX_LIMIT)
    avatar: Literal[profiles.AVATARS] | None = None
    notice_seen: Literal[True] | None = None


class LeaderboardChoice(Request):
    joined: bool


class SubjectUpdate(Request):
    """Leave a field out to keep it. Send exam_date as null to clear it. course_id shares the
    practice results with the faculty of that course, and null stops sharing."""
    name: Name | None = None
    exam_date: date | None = None
    course_id: RecordId | None = None


class PlanCreate(Request):
    topics: list[Title] = Field(min_length=1, max_length=30)
    exam_date: date
    minutes_per_topic: Literal[25, 50, 75, 100] = 50
    start_time: time = time(18, 0)


class TaskCreate(Request):
    title: Title
    deadline: date
    minutes: int = Field(60, ge=10, le=600)
    subject_id: RecordId | None = None


class ScheduleBuild(Request):
    task_ids: list[RecordId] = Field(min_length=1, max_length=200)
    start_time: time = time(18, 0)


class MoveFile(Request):
    to_subject_id: RecordId


class PastedNotes(Request):
    title: Title
    text: str = Field(min_length=1, max_length=200_000)


class NextActivity(Request):
    minutes: int = Field(30, ge=5, le=240)


class TopicsRequest(Request):
    count: int = Field(8, ge=4, le=15)


class NotesRequest(Request):
    """Leave files empty to use every file of the subject, or of the whole library."""
    files: list[str] = Field([], max_length=100)
    topic: str = Field("", max_length=200)
    subject_id: RecordId | None = None


class NoteCreate(Request):
    title: Title
    content: str = Field(min_length=1, max_length=200_000)
    subject_id: RecordId | None = None


class Highlight(Request):
    """Marks the characters from start up to end in the note as shown on the page."""
    start: int = Field(ge=0, le=1_000_000)
    end: int = Field(ge=1, le=1_000_000)
    style: Literal["yellow", "green", "pink", "underline"]

    @model_validator(mode="after")
    def not_empty(self):
        if self.end <= self.start:
            raise ValueError("end must be after start")
        return self


class Highlights(Request):
    highlights: list[Highlight] = Field(max_length=2000)


class ChatQuestion(Request):
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1,
                                               max_length=2000)]
    detailed: bool = True
    subject_id: RecordId | None = None


class QuizRequest(Request):
    topic: Title
    count: Literal[5, 10, 15] = 5
    subject_id: RecordId | None = None


class QuizAnswers(Request):
    answers: list[str | None] = Field(max_length=50)


Email = Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, max_length=254,
                                         pattern=r"^[^\s@]+@[^\s@]+\.[^\s@.]+$")]


class PersonCreate(Request):
    name: Name
    email: Email
    role: Literal["student", "faculty", "admin"]
    programme: ShortText = Field("", description="For students, such as BSc")
    year: StudyYear | None = Field(None, description="For students")
    roll_number: ShortText = Field("", description="For students")
    department: ShortText = Field("", description="For faculty")


class PersonUpdate(Request):
    """Leave a field out to keep it. Only a student has a programme, year and roll number,
    and only faculty have a department."""
    name: Name | None = None
    active: bool | None = None
    programme: ShortText | None = None
    year: StudyYear | None = None
    roll_number: ShortText | None = None
    department: ShortText | None = None


class CourseInput(Request):
    code: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=30)]
    name: Name
    term: Annotated[str, StringConstraints(strip_whitespace=True, max_length=50)] = ""


class ProgrammeInput(Request):
    """What the website calls a course. Its subjects are the courses below it."""
    name: Name
    open: bool = Field(True, description="Whether students can register")


class Register(Request):
    subjects: list[RecordId] = Field(min_length=1, max_length=50)


class CoursePeople(Request):
    emails: list[Email] = Field(min_length=1, max_length=500)


class ExamInput(Request):
    name: Name
    type: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
    max_marks: MaxMarks
    exam_date: date | None = None


class MarkEntry(Request):
    """Send marks, or absent, or neither to clear it."""
    student_id: RecordId
    marks: Marks | None = None
    absent: bool = False

    @model_validator(mode="after")
    def one_of_them(self):
        if self.absent and self.marks is not None:
            raise ValueError("Someone who was absent has no marks")
        return self


class MarksSave(Request):
    entries: list[MarkEntry] = Field(min_length=1, max_length=1000)


class Publish(Request):
    published: bool


class AssignmentInput(Request):
    title: Title
    instructions: str = Field("", max_length=5000)
    due_at: Annotated[datetime, AfterValidator(india_time)]
    max_marks: MaxMarks | None = None


class AssignmentUpload(AssignmentInput):
    """The same as a form, with the questions as files."""
    files: list[UploadFile] = Field(default_factory=list)


class HandInEntry(Request):
    """handed_in is true, false, or null to clear the record."""
    student_id: RecordId
    handed_in: bool | None
    marks: Marks | None = None
    feedback: str = Field("", max_length=2000)


Place = Annotated[float, Field(ge=0, le=1)]


class Annotation(Request):
    """A mark on a page. x and y go from 0 to 1, from the top left corner. A line of the pen has
    points, and starts at x and y."""
    page: int = Field(ge=0, lt=1000)
    x: Place
    y: Place
    kind: Literal["tick", "cross", "note", "pen"]
    text: Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)] = ""
    points: list[tuple[Place, Place]] = Field([], max_length=500)

    @model_validator(mode="after")
    def only_the_pen_has_points(self):
        if (len(self.points) >= 2) != (self.kind == "pen") or len(self.points) == 1:
            raise ValueError("A line needs two points or more, and other marks have none")
        return self


class MarkedFile(Request):
    id: str
    annotations: list[Annotation] = Field(max_length=1000)


class Grade(Request):
    handed_in: bool
    marks: Marks | None = None
    feedback: str = Field("", max_length=2000)
    files: list[MarkedFile] = Field(max_length=10, description="Every file the student handed in")
    published: bool = Field(description="Whether the student sees it now")


class Deadline(Request):
    due_at: Annotated[datetime, AfterValidator(india_time)]


class HandInsSave(Request):
    entries: list[HandInEntry] = Field(min_length=1, max_length=1000)


class AttendanceEntry(Request):
    """present is true, false, or null to clear the record."""
    student_id: RecordId
    present: bool | None


class AttendanceSave(Request):
    day: date
    entries: list[AttendanceEntry] = Field(min_length=1, max_length=1000)


class ClassQuizCreate(Request):
    topic: Title


class ClassQuestion(Request):
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
    options: list[OptionText] = Field(min_length=2, max_length=6)
    answer: OptionText = Field(description="The exact text of the correct option")
    explanation: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)] = ""


class ClassQuizSave(ClassQuizCreate):
    questions: list[ClassQuestion] = Field(max_length=50)


class ClassQuizMaterial(ClassQuizCreate):
    """One file, or text."""
    count: int = Field(5, ge=1, le=15)
    text: str = Field("", max_length=300_000)
    file: UploadFile | None = None


class ClassQuizTimes(Request):
    """India time. Leave opens_at out to open now, and closes_at out to close it yourself."""
    opens_at: Annotated[datetime, AfterValidator(india_time)] | None = None
    closes_at: Annotated[datetime, AfterValidator(india_time)] | None = None


class AnnouncementInput(Request):
    """Without a course it goes to the whole college, which only administrators may do."""
    course_id: RecordId | None = None
    title: Title
    body: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)]


class Device(Request):
    id: str = Field(pattern=r"^[A-Za-z0-9_-]{10,200}$", description="Firebase installation ID")


class NotificationsRead(Request):
    up_to: RecordId


# ---- Responses ----

class Account(BaseModel):
    id: int
    name: str
    role: Literal["student", "faculty", "admin"]


class PersonRecord(Account):
    email: str
    active: bool
    can_sign_in: bool
    programme: str
    year: int | None
    roll_number: str | None
    department: str
    photo: UUID | None
    erase_on: date | None = Field(description="When a departed student's study data is deleted")
    erased_on: date | None


class NewPerson(PersonRecord):
    email_sent: bool


class CourseRecord(BaseModel):
    id: int
    code: str
    name: str
    term: str
    students: int
    faculty: int


class CourseMember(Account):
    email: str
    active: bool
    roll_number: str | None


class ExamRecord(BaseModel):
    id: int
    name: str
    type: str
    exam_date: date | None
    max_marks: float


class CourseDetail(CourseRecord):
    people: list[CourseMember]
    exams: list[ExamRecord]


class EmailProblem(BaseModel):
    email: str
    message: str


class CoursePeopleAdded(BaseModel):
    course: CourseDetail
    problems: list[EmailProblem]


class Programme(BaseModel):
    id: int
    name: str
    open: bool
    subjects: int
    students: int


class ProgrammeDetail(Programme):
    subject_list: list[CourseRecord]
    people: list[CourseMember]


class ProgrammeStudentsAdded(BaseModel):
    programme: ProgrammeDetail
    problems: list[EmailProblem]


class OfferedSubject(BaseModel):
    id: int
    code: str
    name: str
    term: str
    enrolled: bool


class OfferedProgramme(BaseModel):
    id: int
    name: str
    open: bool
    registered: bool
    subjects: list[OfferedSubject]


class GroupTotals(BaseModel):
    """Averages in percent. Null means that fewer than 5 students have results."""
    exams: float | None
    assignments: float | None
    quizzes: float | None
    support: int | None = Field(description="How many students are on a support list")


class DepartmentTotals(GroupTotals):
    name: str
    courses: int
    students: int


class CourseTotals(GroupTotals):
    id: int
    code: str
    name: str
    term: str
    students: int


class StudyTotals(BaseModel):
    """The last 7 days."""
    students: int
    minutes: int
    quizzes: int


class Overview(BaseModel):
    smallest_group: int
    students: int
    faculty: int
    totals: GroupTotals
    study: StudyTotals | None
    departments: list[DepartmentTotals]
    courses: list[CourseTotals]


class ActivityEntry(BaseModel):
    id: int
    created_at: str = Field(description="In UTC")
    actor: str | None = Field(description="Null when nobody signed in made the change")
    about: str
    changes: list[str]


class Activity(BaseModel):
    entries: list[ActivityEntry]
    more: bool


class Announcement(BaseModel):
    id: int
    course_id: int | None
    course: str | None = Field(description="Null for the whole college")
    title: str
    body: str
    author: str
    created_at: str = Field(description="In UTC")


class Notification(BaseModel):
    id: int
    kind: str
    title: str
    body: str
    link: str | None
    created_at: str = Field(description="In UTC")
    read: bool


class Notifications(BaseModel):
    unread: int
    items: list[Notification]


class Job(BaseModel):
    """result depends on kind: notes, quiz, chat, topics, schedule, next-activity or files."""
    id: str
    kind: str
    status: Literal["waiting", "running", "finished", "failed"]
    step: int | None
    steps: int | None
    error: str | None = Field(description="Set when failed. Safe to show.")
    result: dict | None


class LibraryFile(BaseModel):
    name: str
    kind: Literal["pdf", "docx", "txt", "md"]
    size: int
    subject_id: int


class Advice(BaseModel):
    action: Literal["Practice", "Revision", "Explanation", "Progression"]
    topic: str | None
    reason: str
    source: str | None


class NoteSummary(BaseModel):
    id: int
    subject_id: int | None      # empty for notes from before 2026-12-31, or a deleted subject
    title: str
    created_at: str = Field(description="UTC")


class Note(NoteSummary):
    content: str
    highlights: list[Highlight]


class ChatMessage(BaseModel):
    id: int
    role: Literal["user", "assistant"]
    message: str
    created_at: str = Field(description="UTC")


class QuizQuestion(BaseModel):
    question: str
    options: list[str]


class ReviewedQuestion(QuizQuestion):
    answer: str
    explanation: str
    given: str | None
    correct: bool


class QuizReview(BaseModel):
    score: int
    total: int
    percent: int
    verdict: str
    questions: list[ReviewedQuestion]


class Quiz(BaseModel):
    id: str
    topic: str
    subject_id: int | None
    asked: int = Field(description="Questions asked for. Fewer may have been made")
    submitted: bool
    questions: list[QuizQuestion]
    review: QuizReview | None


class UnfinishedQuiz(BaseModel):
    id: str
    topic: str
    subject_id: int | None
    questions: int
    created_at: datetime


class QuizResult(BaseModel):
    id: str | None = Field(description="Empty when the questions were not kept")
    kind: Literal["practice", "class"]
    topic: str
    subject_id: int | None
    score: int
    total: int
    taken_at: str = Field(description="UTC")


class Health(BaseModel):
    status: Literal["ok"]
    database: Literal["ok"]


class Profile(BaseModel):
    id: int
    name: str
    course: str
    avatar: str
    photo: UUID | None = Field(None, description="Shown in place of the avatar")
    daily_limit: int
    notice_seen: bool = Field(description="Whether they read what faculty can see")


class Today(BaseModel):
    studied: int
    limit: int
    reached: bool
    due_soon: int
    quizzes: int
    average: int | None
    reminders: list[str]


class DayAttended(BaseModel):
    day: date
    attended: int
    held: int


class Dashboard(BaseModel):
    roll_number: str | None
    year: int | None
    quizzes: int
    average: int | None
    streak: int = Field(description="Days in a row with a quiz or a hand-in, up to today or yesterday")
    best_streak: int
    attendance: list[DayAttended]


class LeaderboardRow(BaseModel):
    me: bool
    name: str
    avatar: str
    photo: UUID | None = Field(None, description="Shown in place of the avatar")
    place: int | None = Field(description="Null until the student joins")
    points: int
    quizzes: int | None = Field(description="What the points are made of, only for the student")
    work: int | None
    streak: int | None


class Leaderboard(BaseModel):
    id: int
    code: str
    name: str
    members: int | None
    mine: LeaderboardRow
    rows: list[LeaderboardRow] = Field(description="The first ten places and the student")


class Leaderboards(BaseModel):
    joined: bool
    boards: list[Leaderboard]


class FacultyTask(BaseModel):
    kind: Literal["grade", "publish_assignment", "publish_exam", "draft_quiz", "release_quiz"]
    id: str
    course_id: int
    course: str
    title: str
    count: int = Field(description="How many students it is about")


class DayMarked(BaseModel):
    day: date
    courses: list[str]


class DayEvent(BaseModel):
    day: date
    title: str


class Named(BaseModel):
    id: int
    name: str


class Missing(BaseModel):
    kind: Literal["sign_in", "faculty", "students", "record", "department"]
    count: int
    first: list[Named]


class AdminDashboard(BaseModel):
    students: int
    faculty: int
    programmes: int
    subjects: int
    with_faculty: int = Field(description="Subjects that someone teaches")
    people: int
    can_sign_in: int
    exam_average: float | None = Field(description="Null when fewer than 5 students have results")
    support: int | None
    missing: list[Missing]
    changes: list[ActivityEntry]
    exams: list[DayEvent]


class FacultyDashboard(BaseModel):
    department: str
    subjects: int
    students: int
    handed_in: int
    graded: int
    quizzes: int
    open_quizzes: int
    support: int = Field(description="Students on the support list")
    tasks: list[FacultyTask]
    attendance: list[DayMarked]
    events: list[DayEvent]


class Exam(BaseModel):
    state: Literal["none", "passed", "today", "ahead"]
    days: int | None
    urgency: Literal["high", "medium", "low"] | None


class Subject(BaseModel):
    id: int
    name: str
    course_id: int | None
    course: str | None      # the code of the course it is shared with
    enrolled: bool = Field(description="Given by the college, so it cannot be renamed or deleted")
    exam_date: date | None
    exam: Exam
    topics_total: int
    topics_mastered: int
    quizzes: int
    quiz_average: int | None
    pending_tasks: int
    next_session: datetime | None


class TopicMastery(BaseModel):
    topic: str
    task: str
    status: Literal["Not started", "Studied", "Quizzed", "Mastered"]
    percent: int | None


class SubjectDetail(Subject):
    topics: list[TopicMastery]


class Message(BaseModel):
    kind: Literal["success", "info", "warning"]
    text: str


class PlanResult(BaseModel):
    tasks: int
    sessions: int
    removed: int
    skipped: int
    messages: list[Message]


class Due(BaseModel):
    state: Literal["overdue", "today", "soon", "later"]
    days: int


class Task(BaseModel):
    id: int
    title: str
    subject_id: int | None
    deadline: date
    due: Due
    minutes: int
    remaining: int


class Session(BaseModel):
    id: int
    task_id: int
    title: str
    topic: str | None
    study_topic: str = Field(description="What to write notes or a quiz about")
    subject_id: int | None
    start_time: datetime
    minutes: int
    state: Literal["done", "missed", "planned"]
    completed_at: datetime | None


class Attempt(BaseModel):
    score: int
    total: int
    taken_at: str = Field(description="UTC")


class TopicScore(BaseModel):
    topic: str
    correct: int
    total: int
    percent: int
    level: Literal["Weak", "Developing", "Strong"]
    attempts: list[Attempt]


class PlanTask(BaseModel):
    id: int
    title: str
    deadline: date
    due: Due
    finished: bool
    minutes: int
    done_minutes: int
    fraction: float
    sessions_done: int
    sessions: list[Session]


class Progress(BaseModel):
    average: int | None
    questions_asked: int = Field(description="In chat, about every subject")
    topics: list[TopicScore]
    recurring: list[str]
    revise: list[str]
    sessions_total: int
    sessions_done: int
    plan: list[PlanTask]


class CourseName(BaseModel):
    id: int
    code: str
    name: str
    term: str


class TaughtExam(ExamRecord):
    recorded: int
    published: int


class AssignmentRecord(BaseModel):
    id: int
    title: str
    instructions: str
    due_at: datetime
    max_marks: float | None


class HandInFile(BaseModel):
    id: str
    name: str
    kind: Literal["jpg", "png", "pdf", "docx"]
    size: int


class TaughtAssignment(AssignmentRecord):
    question_files: list[HandInFile]
    recorded: int
    published: int


class ClassQuizName(BaseModel):
    id: str
    topic: str
    state: Literal["draft", "scheduled", "open", "closed", "released"]
    opens_at: datetime | None
    closes_at: datetime | None


class TaughtQuizSummary(ClassQuizName):
    questions: int
    handed_in: int


class TaughtQuestion(QuizQuestion):
    answer: str
    explanation: str
    right: int = Field(description="How many students answered it correctly")


class StudentScore(BaseModel):
    id: int
    name: str
    roll_number: str | None
    score: int | None
    handed_in_at: datetime | None


class TaughtQuiz(ClassQuizName):
    questions: list[TaughtQuestion]
    students: list[StudentScore]


class ClassQuiz(ClassQuizName):
    course: str
    handed_in_at: datetime | None
    questions: list[QuizQuestion]
    review: QuizReview | None


class MyClassQuiz(ClassQuizName):
    handed_in_at: datetime | None
    score: int | None = Field(description="Set once results are released")
    total: int | None


class SupportEntry(BaseModel):
    id: int
    name: str
    roll_number: str | None
    reasons: list[str]


class SharedTopic(BaseModel):
    topic: str
    percent: int
    level: Literal["Weak", "Developing", "Strong"]
    quizzes: int


class SharedStudy(BaseModel):
    """What one student shares with a course. The numbers are of the last 7 days."""
    id: int
    name: str
    roll_number: str | None
    minutes: int
    days: int
    missed: int
    quizzes: int
    topics: list[SharedTopic]       # of all time, weakest first


class TaughtCourse(CourseName):
    students: int
    exams: list[TaughtExam]
    assignments: list[TaughtAssignment]
    quizzes: list[TaughtQuizSummary]
    support: list[SupportEntry]


class StudentMark(BaseModel):
    id: int
    name: str
    roll_number: str | None
    marks: float | None
    absent: bool
    published: bool


class ExamRegister(ExamRecord):
    students: list[StudentMark]


class SubmittedFile(HandInFile):
    annotations: list[Annotation]


class StudentHandIn(BaseModel):
    id: int
    name: str
    roll_number: str | None
    handed_in: bool | None
    handed_in_at: datetime | None
    files: list[SubmittedFile]
    marks: float | None
    feedback: str
    published: bool


class HandInRegister(AssignmentRecord):
    students: list[StudentHandIn]


class StudentAttendance(BaseModel):
    id: int
    name: str
    roll_number: str | None
    present: bool | None = Field(description="Empty when nothing is recorded for this day")
    attended: int
    held: int


class AttendanceDay(BaseModel):
    day: date
    saved: bool
    days: list[date] = Field(description="Every day with attendance, newest first")
    students: list[StudentAttendance]


class MyAttendance(BaseModel):
    attended: int
    held: int


class MyExam(ExamRecord):
    marks: float | None
    absent: bool
    published: bool


class MyAssignment(AssignmentRecord):
    question_files: list[HandInFile]
    past: bool
    handed_in: bool | None = Field(description="What faculty published")
    handed_in_at: datetime | None = Field(description="When the student sent these files")
    files: list[SubmittedFile]
    marks: float | None
    feedback: str
    published: bool


class MyCourse(CourseName):
    exams: list[MyExam]
    assignments: list[MyAssignment]
    quizzes: list[MyClassQuiz]
    attendance: MyAttendance
