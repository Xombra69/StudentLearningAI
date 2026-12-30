"""Announcements, for every role."""
from typing import Annotated

from fastapi import APIRouter, Depends, Response

from app.core.identity import Person, needs
from app.schemas import Announcement, AnnouncementInput, RecordId
from app.services import announcements

router = APIRouter(prefix="/announcements", tags=["Announcements"])
Author = Annotated[dict, Depends(needs("faculty", "admin"))]


@router.get("", response_model=list[Announcement])
def list_announcements(person: Person):
    """The newest 100 for this person: of the whole college and of their courses."""
    return announcements.newest(person["id"])


@router.post("", response_model=list[Announcement], status_code=201)
def post_announcement(author: Author, new: AnnouncementInput):
    """Students are notified at once. Without a course it goes to the whole college."""
    return announcements.post(author, new.title, new.body, new.course_id)


@router.delete("/{announcement_id}", status_code=204)
def remove_announcement(author: Author, announcement_id: RecordId):
    announcements.remove(author["id"], announcement_id)
    return Response(status_code=204)
