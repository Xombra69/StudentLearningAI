"""What the API accepts and returns. Times are India time, without a zone."""
from datetime import date, datetime, time
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.services import profiles

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
RecordId = Annotated[int, Field(ge=1, lt=2**63)]


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid")       # a misspelt field is an error


# ---- Requests ----

class ProfileUpdate(Request):
    daily_limit: int | None = Field(None, ge=profiles.MIN_LIMIT, le=profiles.MAX_LIMIT)
    avatar: Literal[profiles.AVATARS] | None = None


class SubjectCreate(Request):
    name: Name


class SubjectUpdate(Request):
    """Leave a field out to keep it. Send exam_date as null to clear it."""
    name: Name | None = None
    exam_date: date | None = None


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


# ---- Responses ----

class Health(BaseModel):
    status: Literal["ok"]
    database: Literal["ok"]


class Profile(BaseModel):
    id: int
    name: str
    course: str
    avatar: str
    daily_limit: int


class Today(BaseModel):
    studied: int
    limit: int
    reached: bool
    due_soon: int
    quizzes: int
    average: int | None
    reminders: list[str]


class Exam(BaseModel):
    state: Literal["none", "passed", "today", "ahead"]
    days: int | None
    urgency: Literal["high", "medium", "low"] | None


class Subject(BaseModel):
    id: int
    name: str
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
    subject_id: int | None
    start_time: datetime
    minutes: int
    state: Literal["done", "missed", "planned"]
    completed_at: datetime | None


class Unscheduled(BaseModel):
    title: str
    minutes: int


class ScheduleResult(BaseModel):
    sessions: list[Session]
    unscheduled: list[Unscheduled]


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
    finished: bool
    minutes: int
    done_minutes: int
    fraction: float
    sessions_done: int
    sessions: list[Session]


class Progress(BaseModel):
    average: int | None
    topics: list[TopicScore]
    recurring: list[str]
    revise: list[str]
    sessions_total: int
    sessions_done: int
    plan: list[PlanTask]
