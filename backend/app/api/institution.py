"""Totals of the institution and the activity log, for administrators."""
from typing import Annotated, Literal

from fastapi import APIRouter, Query

from app.core.identity import Admin
from app.schemas import Activity, AdminDashboard, Overview, RecordId
from app.services import admin_dashboard, institution

router = APIRouter(prefix="/admin", tags=["Institution"])


@router.get("/dashboard", response_model=AdminDashboard)
def read_dashboard(admin: Admin):
    """The size of the institution, what is missing, and the latest changes."""
    return admin_dashboard.read(admin["id"])


@router.get("/overview", response_model=Overview)
def read_overview(admin: Admin):
    """Averages in percent. A group of fewer than 5 students is null."""
    return institution.overview(admin["id"])


@router.get("/activity", response_model=Activity)
def read_activity(admin: Admin, before: RecordId | None = None,
                  show: Literal[tuple(institution.FILTERS)] = "all",
                  search: Annotated[str, Query(max_length=100, pattern="^[^\0]*$")] = ""):
    """Changes to marks, exams and accounts, newest first. Send the last ID as before for more."""
    return institution.activity(admin["id"], show, search, before)
