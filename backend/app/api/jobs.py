from fastapi import APIRouter

from app.core.identity import Student
from app.schemas import Job
from app.services import jobs

router = APIRouter(prefix="/jobs", tags=["Background jobs"])


@router.get("/current", response_model=Job | None)
def current_job(student: Student):
    """The job being worked on, or null. Lets a refreshed page find it again."""
    return jobs.current(student["id"])


@router.get("/{job_id}", response_model=Job)
def read_job(student: Student, job_id: str):
    """Ask every second or two until status is finished or failed."""
    return jobs.get(student["id"], job_id)
