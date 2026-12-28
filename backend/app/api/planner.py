from typing import Literal

from fastapi import APIRouter, Response

from app.core.errors import NotFound, RuleError
from app.core.identity import Student
from app.database import db
from app.schemas import (RecordId, ScheduleBuild, ScheduleResult, Session, Task,
                         TaskCreate)
from app.services import planner
from app.utils import clock

router = APIRouter(tags=["Planner"])


def with_state(sessions):
    now = clock.now()
    return [{**s, "state": planner.session_state(s, now)} for s in sessions]


def as_task(task):
    return {**task, "due": planner.due_status(task["deadline"])}


@router.get("/tasks", response_model=list[Task])
def list_tasks(student: Student):
    """Unfinished tasks, nearest deadline first."""
    return [as_task(t) for t in planner.tasks_by_deadline(student["id"])]


@router.post("/tasks", response_model=Task, status_code=201)
def add_task(student: Student, new: TaskCreate):
    if new.subject_id is not None and not db.get_subject(student["id"], new.subject_id):
        raise NotFound("Subject")
    if new.deadline < clock.today():
        raise RuleError("The deadline cannot be in the past.")
    task_id = planner.add_task(student["id"], new.title, new.deadline, new.minutes,
                               new.subject_id)
    return as_task(next(t for t in db.get_tasks(student["id"]) if t["id"] == task_id))


@router.post("/tasks/{task_id}/done", status_code=204)
def finish_task(student: Student, task_id: RecordId):
    """Mark the whole task done and remove its planned sessions."""
    if not db.complete_task(student["id"], task_id):
        raise NotFound("Task")
    return Response(status_code=204)


@router.get("/sessions", response_model=list[Session])
def list_sessions(student: Student,
                  state: Literal["done", "missed", "planned"] | None = None):
    return [s for s in with_state(db.get_sessions(student["id"]))
            if state is None or s["state"] == state]


@router.post("/sessions/{session_id}/done", status_code=204)
def finish_session(student: Student, session_id: RecordId):
    if not db.complete_session(student["id"], session_id):
        raise NotFound("Session")
    return Response(status_code=204)


@router.put("/schedule", response_model=ScheduleResult)
def build_schedule(student: Student, build: ScheduleBuild):
    """Plan the chosen tasks. Tasks left out keep their sessions.

    A task without topics asks Gemini for them. If that fails, plain part names are used."""
    chosen = set(build.task_ids)
    if not chosen <= {t["id"] for t in db.get_tasks(student["id"])}:
        raise NotFound("Task")
    unscheduled = planner.build_schedule(student["id"], chosen, build.start_time)
    sessions = [s for s in with_state(db.get_sessions(student["id"]))
                if s["task_id"] in chosen and s["state"] != "done"]
    return {"sessions": sessions,
            "unscheduled": [{"title": t, "minutes": m} for t, m in unscheduled.items()]}
