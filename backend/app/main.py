"""Starts the API. Run from the backend folder:

    .venv\\Scripts\\python -m uvicorn app.main:app --reload
"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from psycopg import OperationalError
from psycopg.errors import UniqueViolation

from app import config
from app.api import (account, announcements, class_quizzes, courses, institution, jobs, library,
                     notifications, planner, profile, programmes, progress, study, subjects, teaching)
from app.core.errors import NotFound, RuleError
from app.core.identity import check_safe_to_start
from app.core.limits import BodyLimit, SafeAnswers
from app.database import db
from app.firebase import FirebaseError
from app.schemas import Health
from app.services.jobs import Worker

log = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def lifespan(app):
    check_safe_to_start()
    db.check()
    worker = Worker()
    worker.start()
    yield
    worker.stop()
    db.close()


LOCAL = config.APP_ENV == "local"

app = FastAPI(
    title="Student Learning API", version="0.4.0", lifespan=lifespan,
    openapi_url="/openapi.json" if LOCAL else None,     # no public documentation page
    description="Runs on your own computer with a copy of the data. Click **Authorize** "
                "and enter a student ID to try the requests. Times are India time.")
app.add_middleware(BodyLimit)
app.add_middleware(CORSMiddleware, allow_origins=config.WEB_ORIGINS,
                   allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
                   allow_headers=["Content-Type", "Authorization"])
app.add_middleware(TrustedHostMiddleware, allowed_hosts=config.ALLOWED_HOSTS)
app.add_middleware(SafeAnswers)        # added last, so it covers the refusals above too


@app.exception_handler(RuleError)
def rule_broken(request: Request, error: RuleError):
    return JSONResponse({"detail": str(error)}, status_code=409)


@app.exception_handler(NotFound)
def not_found(request: Request, error: NotFound):
    return JSONResponse({"detail": str(error)}, status_code=404)


@app.exception_handler(UniqueViolation)
def already_exists(request: Request, error: UniqueViolation):
    return JSONResponse({"detail": "That already exists."}, status_code=409)


@app.exception_handler(OperationalError)
def database_unreachable(request: Request, error: OperationalError):
    log.error("%s %s: the database cannot be reached", request.method, request.url.path)
    return JSONResponse({"detail": "The service is not available right now. Try again soon."},
                        status_code=503)


@app.exception_handler(FirebaseError)
def firebase_problem(request: Request, error: FirebaseError):
    log.error("%s %s: Firebase: %s", request.method, request.url.path, error)
    return JSONResponse({"detail": "The sign-in service did not respond. Try again soon."},
                        status_code=503)


@app.exception_handler(Exception)
def unexpected(request: Request, error: Exception):
    # The details are printed in the terminal by the server, never sent to the browser
    log.error("%s %s failed: %s", request.method, request.url.path, type(error).__name__)
    return JSONResponse({"detail": "Something went wrong. Try again."}, status_code=500)


@app.get("/health", response_model=Health, tags=["Health"])
def health():
    db.check()
    return {"status": "ok", "database": "ok"}


for part in (account, courses, programmes, institution, profile, subjects, library, planner,
             study, progress, jobs, teaching, class_quizzes, notifications, announcements):
    app.include_router(part.router)
