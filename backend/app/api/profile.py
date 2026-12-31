from fastapi import APIRouter

from app.core.identity import Student
from app.database import db
from app.schemas import Dashboard, Profile, ProfileUpdate, Today
from app.services import planner, profiles, progress

router = APIRouter(tags=["Profile and today"])


def as_profile(student):
    return {**student, "avatar": profiles.avatar_of(student),
            "daily_limit": profiles.daily_limit(student)}


@router.get("/me", response_model=Profile)
def read_profile(student: Student):
    return as_profile(student)


@router.patch("/me", response_model=Profile)
def change_profile(student: Student, change: ProfileUpdate):
    if change.daily_limit is not None:
        db.set_daily_limit(student["id"], change.daily_limit)
    if change.avatar is not None:
        db.set_avatar(student["id"], change.avatar)
    if change.notice_seen:
        db.set_notice_seen(student["id"])
    return as_profile(db.get_student(student["id"]))


@router.get("/today", response_model=Today)
def today(student: Student):
    """Today's numbers and reminders."""
    with db.transaction():
        return {**progress.today_stats(student["id"]),
                "reminders": planner.reminders(student["id"])}


@router.get("/dashboard", response_model=Dashboard)
def dashboard(student: Student):
    """What only the student's dashboard shows."""
    with db.transaction():
        return progress.dashboard(student["id"])
