"""The signed-in person, and the administrator's list of people."""
from typing import Literal

from fastapi import APIRouter, Response

from app.core.identity import Admin, Person
from app.schemas import Account, NewPerson, PersonCreate, PersonRecord, PersonUpdate, RecordId
from app.services import accounts

router = APIRouter()


@router.get("/account", response_model=Account, tags=["Account"])
def read_account(person: Person):
    """Who is signed in, and their role. The website uses it to choose the right pages."""
    return person


@router.get("/admin/people", response_model=list[PersonRecord], tags=["Administrator"])
def list_people(admin: Admin, role: Literal["student", "faculty", "admin"] | None = None):
    return accounts.people(admin["id"], role)


@router.post("/admin/people", response_model=NewPerson, status_code=201, tags=["Administrator"])
def add_person(admin: Admin, new: PersonCreate):
    """Create an account. Firebase emails the person a link for choosing a password."""
    return accounts.add(admin["id"], **new.model_dump())


@router.patch("/admin/people/{person_id}", response_model=PersonRecord, tags=["Administrator"])
def change_person(admin: Admin, person_id: RecordId, change: PersonUpdate):
    """Correct someone's details, or switch their account off or on."""
    return accounts.change(admin["id"], person_id, **change.model_dump(exclude_unset=True))


@router.delete("/admin/people/{person_id}/photo", response_model=PersonRecord, tags=["Administrator"])
def remove_photo(admin: Admin, person_id: RecordId):
    """For a photo that should not be there. The student gets their earlier picture back."""
    return accounts.remove_photo(admin["id"], person_id)


@router.post("/admin/people/{person_id}/invite", status_code=204, tags=["Administrator"])
def invite_person(admin: Admin, person_id: RecordId):
    """Send the email for choosing a password again."""
    accounts.invite_again(admin["id"], person_id)
    return Response(status_code=204)
