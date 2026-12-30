"""A student's notifications."""
from fastapi import APIRouter, Response

from app.core.identity import Student
from app.schemas import Device, Notifications, NotificationsRead
from app.services import notifications, push

router = APIRouter(tags=["Notifications"])


@router.get("/notifications", response_model=Notifications)
def list_notifications(student: Student):
    """The newest 50, and how many are unread in total."""
    return notifications.newest(student["id"])


@router.post("/notifications/read", status_code=204)
def mark_read(student: Student, seen: NotificationsRead):
    """Mark everything up to this ID as read."""
    notifications.mark_read(student["id"], seen.up_to)
    return Response(status_code=204)


# ---- Push messages ----

@router.put("/devices", status_code=204)
def register_device(student: Student, device: Device):
    """Send this student's notifications to this browser too."""
    push.register(student["id"], device.id)
    return Response(status_code=204)


@router.delete("/devices", status_code=204)
def remove_device(student: Student, device: Device):
    push.remove(student["id"], device.id)
    return Response(status_code=204)


@router.post("/devices/test", status_code=204)
def test_device(student: Student, device: Device):
    push.test(student["id"], device.id)
    return Response(status_code=204)
