from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.identity import needs
from app.schemas import Job
from app.services import jobs

router = APIRouter(prefix="/jobs", tags=["Background jobs"])
Owner = Annotated[dict, Depends(needs("student", "faculty"))]


@router.get("/current", response_model=Job | None)
def current_job(owner: Owner):
    """The job being worked on, or null. Lets a refreshed page find it again."""
    return jobs.current(owner["id"])


@router.get("/{job_id}", response_model=Job)
def read_job(owner: Owner, job_id: str):
    """Ask every second or two until status is finished or failed."""
    return jobs.get(owner["id"], job_id)
