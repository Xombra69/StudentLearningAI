"""Slow work that runs in the background.

A request saves a job and returns at once. A worker thread runs it, and the website asks
for its progress. Jobs are kept in the database, so a restart does not lose them."""
import json
import logging
import shutil
import sqlite3
import threading
import time
import uuid
from datetime import timedelta

from app import config
from app.core.errors import NotFound, RuleError
from app.database import db
from app.utils import clock, llm_client

AI_JOBS_PER_DAY = 40
KEEP_DAYS = 7           # finished jobs are deleted after this
MAX_TRIES = 2           # a job interrupted twice is not started again
log = logging.getLogger("uvicorn.error")
_wake = threading.Event()


def create(student_id, kind, params, uses_ai=True, job_id=None):
    """Save a job for the worker. Each student can have one at a time."""
    now = clock.now()
    job_id = job_id or uuid.uuid4().hex
    try:
        with db.transaction(), db.get_connection() as conn:
            # Saved first, so that two requests at once cannot both pass the limit
            conn.execute(
                "INSERT INTO jobs (id, student_id, kind, params, uses_ai, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (job_id, student_id, kind, json.dumps(params), int(uses_ai),
                 now.isoformat(timespec="seconds")))
            used = conn.execute(
                "SELECT COUNT(*) FROM jobs WHERE student_id = ? AND uses_ai = 1 "
                "AND created_at >= ?", (student_id, now.date().isoformat())).fetchone()[0]
            if uses_ai and used > AI_JOBS_PER_DAY:
                raise RuleError(f"You have used today's {AI_JOBS_PER_DAY} AI requests. "
                                "They reset at midnight.")
    except sqlite3.IntegrityError:
        raise RuleError("Your last request is still being worked on. "
                        "Wait for it to finish.") from None
    _wake.set()
    return get(student_id, job_id)


def get(student_id, job_id):
    with db.get_connection() as conn:
        row = conn.execute("SELECT * FROM jobs WHERE id = ? AND student_id = ?",
                           (job_id, student_id)).fetchone()
    if row is None:
        raise NotFound("Job")
    return _describe(row)


def current(student_id):
    """The student's waiting or running job, so a refreshed page can find it again."""
    with db.get_connection() as conn:
        row = conn.execute("SELECT * FROM jobs WHERE student_id = ? "
                           "AND status IN ('waiting', 'running')", (student_id,)).fetchone()
    return _describe(row) if row else None


def _describe(row):
    return {"id": row["id"], "kind": row["kind"], "status": row["status"],
            "step": row["step"], "steps": row["steps"], "error": row["error"],
            "result": json.loads(row["result"]) if row["result"] else None}


# ---- The worker ----

def recover():
    """After a restart: run interrupted jobs again, and tidy up old ones."""
    old = (clock.now() - timedelta(days=KEEP_DAYS)).isoformat(timespec="seconds")
    with db.get_connection() as conn:
        conn.execute("UPDATE jobs SET status = 'failed', finished_at = ?, "
                     "error = 'This was interrupted. Try again.' "
                     "WHERE status = 'running' AND tries >= ?",
                     (clock.now().isoformat(timespec="seconds"), MAX_TRIES))
        conn.execute("UPDATE jobs SET status = 'waiting' WHERE status = 'running'")
        conn.execute("DELETE FROM jobs WHERE finished_at < ?", (old,))
        waiting = {r["id"] for r in conn.execute("SELECT id FROM jobs WHERE status = 'waiting'")}
    if config.UPLOAD_DIR.exists():
        for folder in config.UPLOAD_DIR.iterdir():
            if folder.name not in waiting:
                shutil.rmtree(folder, ignore_errors=True)


def _take_next():
    with db.get_connection() as conn:
        return conn.execute(
            "UPDATE jobs SET status = 'running', tries = tries + 1 WHERE id = "
            "(SELECT id FROM jobs WHERE status = 'waiting' ORDER BY created_at, rowid LIMIT 1) "
            "RETURNING *").fetchone()


def run_next():
    """Run one waiting job. Returns False if there was none."""
    from app.services import job_kinds

    job = _take_next()
    if job is None:
        return False

    def progress(step, steps):
        with db.get_connection() as conn:
            conn.execute("UPDATE jobs SET step = ?, steps = ? WHERE id = ?",
                         (step, steps, job["id"]))

    result = error = None
    started = time.monotonic()
    with llm_client.measure() as usage:
        try:
            result = job_kinds.run(job["kind"], job["student_id"], job["id"],
                                   json.loads(job["params"]), progress)
        except (RuleError, NotFound) as problem:
            error = str(problem)
        except Exception as problem:
            log.error("Job %s (%s) failed: %s", job["id"], job["kind"], type(problem).__name__)
            error = "This could not be finished. Try again in a minute."
    finished = clock.now().isoformat(timespec="seconds")
    status = "failed" if error else "finished"
    with db.get_connection() as conn:
        conn.execute(
            "UPDATE jobs SET status = ?, result = ?, error = ?, finished_at = ? WHERE id = ?",
            (status, None if error else json.dumps(result), error, finished, job["id"]))
        conn.execute(
            "INSERT INTO agent_runs (student_id, kind, outcome, seconds, calls, input_tokens, "
            "output_tokens, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (job["student_id"], job["kind"], status, round(time.monotonic() - started, 2),
             usage["calls"], usage["input_tokens"], usage["output_tokens"], finished))
    return True


class Worker:
    """Runs jobs one after another in a thread beside the API."""

    def __init__(self):
        self._stopping = threading.Event()
        self._thread = threading.Thread(target=self._loop, name="jobs", daemon=True)

    def start(self):
        recover()
        self._thread.start()

    def stop(self):
        """Let the current job finish if it is quick. Otherwise it restarts next time."""
        self._stopping.set()
        _wake.set()
        self._thread.join(timeout=5)

    def _loop(self):
        while not self._stopping.is_set():
            _wake.clear()
            try:
                while not self._stopping.is_set() and run_next():
                    pass
            except Exception as problem:
                log.error("The job worker had a problem: %s", type(problem).__name__)
            _wake.wait(timeout=5)
