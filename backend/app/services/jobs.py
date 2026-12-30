"""Slow work that runs in the background.

A request saves a job and returns at once. A worker thread runs it, and the website asks
for its progress. Jobs are kept in the database, so a restart does not lose them."""
import json
import logging
import shutil
import threading
import time
import uuid
from datetime import datetime

from psycopg.errors import UniqueViolation

from app import config
from app.core.errors import NotFound, RuleError
from app.database import db
from app.services import departed, push
from app.utils import clock, llm_client

AI_JOBS_PER_DAY = 40
KEEP_DAYS = 7           # finished jobs are deleted after this
PUSH_EVERY = 10         # seconds between looking for messages to send
TIDY_FIRST, TIDY_EVERY = 60, 3600      # seconds: the free server is rarely awake for long
MAX_TRIES = 2           # a job interrupted twice is not started again
log = logging.getLogger("uvicorn.error")
# Reading files is slow, so it has a worker of its own: True for files, False for the rest
_wake = {True: threading.Event(), False: threading.Event()}


def create(student_id, kind, params, uses_ai=True, job_id=None):
    """Save a job for the worker. Each student can have one at a time."""
    job_id = job_id or uuid.uuid4().hex
    midnight = datetime.combine(clock.today(), datetime.min.time(), clock.INDIA)
    try:
        with db.get_connection(student_id) as conn:
            # Saved first, so that two requests at once cannot both pass the limit
            conn.execute(
                "INSERT INTO app.jobs (institution_id, id, user_id, kind, params, uses_ai) "
                "VALUES (app.my_institution(), %s, %s, %s, %s, %s)",
                (job_id, student_id, kind, json.dumps(params), uses_ai))
            used = conn.execute(
                "SELECT count(*) AS n FROM app.jobs WHERE user_id = %s AND uses_ai "
                "AND created_at >= %s", (student_id, midnight)).fetchone()["n"]
            if uses_ai and used > AI_JOBS_PER_DAY:
                raise RuleError(f"You have used today's {AI_JOBS_PER_DAY} AI requests. "
                                "They reset at midnight.")
    except UniqueViolation:
        raise RuleError("Your last request is still being worked on. "
                        "Wait for it to finish.") from None
    _wake[kind == "files"].set()
    return get(student_id, job_id)


def get(student_id, job_id):
    with db.get_connection(student_id) as conn:
        row = conn.execute("SELECT * FROM app.jobs WHERE id = %s AND user_id = %s",
                           (db.as_uuid(job_id), student_id)).fetchone()
    if row is None:
        raise NotFound("Job")
    return _describe(row)


def current(student_id):
    """The student's waiting or running job, so a refreshed page can find it again."""
    with db.get_connection(student_id) as conn:
        row = conn.execute("SELECT * FROM app.jobs WHERE user_id = %s "
                           "AND status IN ('waiting', 'running')", (student_id,)).fetchone()
    return _describe(row) if row else None


def _describe(row):
    return {"id": row["id"].hex, "kind": row["kind"], "status": row["status"],
            "step": row["step"], "steps": row["steps"], "error": row["error"],
            "result": row["result"]}


# ---- The worker ----

def recover():
    """After a restart: run interrupted jobs again, and tidy up old ones."""
    with db.get_connection() as conn:
        waiting = {r["id"].hex for r in conn.execute(
            "SELECT id FROM app.recover_jobs(%s, %s) AS id", (MAX_TRIES, KEEP_DAYS))}
    if config.UPLOAD_DIR.exists():
        for folder in config.UPLOAD_DIR.iterdir():
            if folder.name not in waiting:
                shutil.rmtree(folder, ignore_errors=True)


def _take_next(files=None):
    with db.get_connection() as conn:
        return conn.execute("SELECT * FROM app.take_job(%s)", (files,)).fetchone()


def run_next(files=None):
    """Run one waiting job. Returns False if there was none.

    files: True for uploads only, False for everything else, None for any."""
    from app.services import job_kinds

    job = _take_next(files)
    if job is None:
        return False
    student_id = job["user_id"]

    def progress(step, steps):
        with db.get_connection(student_id) as conn:
            conn.execute("UPDATE app.jobs SET step = %s, steps = %s WHERE id = %s",
                         (step, steps, job["id"]))

    result = error = None
    started = time.monotonic()
    with llm_client.measure() as usage:
        try:
            result = job_kinds.run(job["kind"], student_id, job["id"].hex, job["params"],
                                   progress)
        except (RuleError, NotFound) as problem:
            error = str(problem)
        except Exception as problem:
            log.error("Job %s (%s) failed: %s", job["id"].hex, job["kind"], type(problem).__name__)
            error = "This could not be finished. Try again in a minute."
    status = "failed" if error else "finished"
    with db.get_connection(student_id) as conn:
        conn.execute(
            "UPDATE app.jobs SET status = %s, result = %s, error = %s, finished_at = now() "
            "WHERE id = %s", (status, None if error else json.dumps(result), error, job["id"]))
        conn.execute(
            "INSERT INTO app.agent_runs (institution_id, user_id, kind, outcome, seconds, calls, "
            "input_tokens, output_tokens) VALUES (app.my_institution(), %s, %s, %s, %s, %s, %s, %s)",
            (student_id, job["kind"], status, round(time.monotonic() - started, 2),
             usage["calls"], usage["input_tokens"], usage["output_tokens"]))
    return True


class Worker:
    """Threads beside the API: one reads files, one runs every other job, one sends messages
    and one deletes the study data of students who left long ago."""

    def __init__(self):
        self._stopping = threading.Event()
        self._threads = [threading.Thread(target=self._loop, args=(files,), daemon=True,
                                          name="files" if files else "jobs")
                         for files in _wake]
        self._threads.append(threading.Thread(target=self._send_messages, daemon=True,
                                              name="messages"))
        self._threads.append(threading.Thread(target=self._tidy, daemon=True, name="tidy"))

    def start(self):
        recover()
        for thread in self._threads:
            thread.start()

    def stop(self):
        """Let current jobs finish if they are quick. Otherwise they restart next time."""
        self._stopping.set()
        for wake in _wake.values():
            wake.set()
        deadline = time.monotonic() + 5
        for thread in self._threads:
            thread.join(timeout=max(0, deadline - time.monotonic()))

    def _send_messages(self):
        while not self._stopping.wait(PUSH_EVERY):
            try:
                push.send_waiting()
            except Exception as problem:
                log.error("Messages could not be sent: %s", type(problem).__name__)

    def _tidy(self):
        pause = TIDY_FIRST
        while not self._stopping.wait(pause):
            pause = TIDY_EVERY
            try:
                departed.erase_due()
            except Exception as problem:
                log.error("Old study data could not be deleted: %s", type(problem).__name__)

    def _loop(self, files):
        while not self._stopping.is_set():
            _wake[files].clear()
            try:
                while not self._stopping.is_set() and run_next(files):
                    pass
            except Exception as problem:
                log.error("A job worker had a problem: %s", type(problem).__name__)
            _wake[files].wait(timeout=5)
