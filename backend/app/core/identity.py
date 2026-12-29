"""Who is making the request, and what they may do.

The website sends the person's Firebase token. Their role comes from our database on every
request, never from the browser, so a change works at once.

On your own computer only, the header X-Test-Student can say which student to act as."""
import os
from typing import Annotated

from fastapi import Depends, HTTPException
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials, HTTPBearer

from app import config, firebase
from app.database import db
from app.services import accounts

HOST_MARKERS = ("RENDER", "VERCEL", "DYNO", "K_SERVICE", "FLY_APP_NAME",
                "RAILWAY_ENVIRONMENT", "WEBSITE_SITE_NAME", "AWS_EXECUTION_ENV")

bearer = HTTPBearer(auto_error=False, description="A Firebase ID token")
test_student = APIKeyHeader(
    name="X-Test-Student", auto_error=False,
    description="The ID of the student to act as. For testing on this computer only.")


def check_safe_to_start():
    """Refuse to run with settings that would be unsafe."""
    if config.APP_ENV == "local":
        found = [name for name in HOST_MARKERS if os.getenv(name)]
        if found:
            raise RuntimeError(f"This looks like a server ({found[0]} is set). There, APP_ENV "
                               "must be production.")
        return
    if config.APP_ENV != "production":
        raise RuntimeError("Set APP_ENV to local on your own computer, or production on a server.")
    problems = []
    if os.getenv("DATABASE_URL"):
        problems.append("remove DATABASE_URL: the administrator login must not be on a server")
    for name in ("APP_DATABASE_URL", "SUPABASE_SECRET_KEY", "FIREBASE_ADMIN_JSON", "WEB_ORIGINS"):
        if not os.getenv(name):
            problems.append(f"set {name}")
    if any(not origin.startswith("https://") or "*" in origin for origin in config.WEB_ORIGINS):
        problems.append("WEB_ORIGINS may only contain https addresses")
    if any("*" in host or host in ("localhost", "127.0.0.1") for host in config.ALLOWED_HOSTS):
        problems.append("set ALLOWED_HOSTS to this server's own address")
    if problems:
        raise RuntimeError("Not safe to start: " + "; ".join(problems))


def current_person(token: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
                   test: Annotated[str | None, Depends(test_student)]) -> dict:
    """The signed-in person: id, institution_id, role and name."""
    if token is not None:
        try:
            person = accounts.signed_in(firebase.check_token(token.credentials))
        except firebase.NotSignedIn:
            raise HTTPException(401, "Sign in again") from None
        if person is None:
            raise HTTPException(403, "This account has no access. Ask your administrator.")
        return person
    if config.APP_ENV == "local" and test and test.isascii() and test.isdigit() and len(test) < 10:
        student = db.get_student(int(test))
        if student:
            return {"id": student["id"], "role": "student", "name": student["name"]}
    raise HTTPException(401, "Sign in first")


Person = Annotated[dict, Depends(current_person)]


def needs(*roles):
    def check(person: Person) -> dict:
        if person["role"] not in roles:
            raise HTTPException(403, "You do not have access to this.")
        return person
    return check


def current_student(person: Annotated[dict, Depends(needs("student"))]) -> dict:
    student = db.get_student(person["id"])
    if student is None:
        raise HTTPException(403, "This account has no student profile. Ask your administrator.")
    return student


Student = Annotated[dict, Depends(current_student)]
Faculty = Annotated[dict, Depends(needs("faculty"))]
Admin = Annotated[dict, Depends(needs("admin"))]
