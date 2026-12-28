"""Who is making the request.

TEMPORARY: until Firebase sign-in is added in step 6, a header says which student to
act as. Anyone could send it, so check_safe_to_start() refuses to run on a server."""
import os
from typing import Annotated

from fastapi import Depends, HTTPException
from fastapi.security import APIKeyHeader

from app import config
from app.database import db

HOST_MARKERS = ("RENDER", "VERCEL", "DYNO", "K_SERVICE", "FLY_APP_NAME",
                "RAILWAY_ENVIRONMENT", "WEBSITE_SITE_NAME", "AWS_EXECUTION_ENV")

test_student = APIKeyHeader(
    name="X-Test-Student", auto_error=False,
    description="The ID of the student to act as. For testing on this computer only.")


def check_safe_to_start():
    if config.APP_ENV != "local":
        raise RuntimeError("There is no real sign-in yet, so the API only runs on your own "
                           "computer. Set APP_ENV=local in backend/.env.")
    found = [name for name in HOST_MARKERS if os.getenv(name)]
    if found:
        raise RuntimeError(f"This looks like a server ({found[0]} is set). The API must not "
                           "run there until real sign-in is added.")


def current_student(value: Annotated[str | None, Depends(test_student)]) -> dict:
    student = (db.get_student(int(value))
               if value and value.isascii() and value.isdigit() and len(value) < 10 else None)
    if student is None:
        raise HTTPException(401, "Sign in first")
    return student


Student = Annotated[dict, Depends(current_student)]
