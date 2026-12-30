"""A student's notifications."""
from fastapi import APIRouter, Response

from app.core.identity import Student
from app.schemas import Notifications, NotificationsRead
from app.services import notifications

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get("", response_model=Notifications)
def list_notifications(student: Student):
    """The newest 50, and how many are unread in total."""
    return notifications.newest(student["id"])


@router.post("/read", status_code=204)
def mark_read(student: Student, seen: NotificationsRead):
    """Mark everything up to this ID as read."""
    notifications.mark_read(student["id"], seen.up_to)
    return Response(status_code=204)
