"""Where uploaded files are kept.

With SUPABASE_SECRET_KEY set, that is a private bucket in Supabase, which only this server
can open. Without it, a private folder on this computer, for tests and development.
Paths are made here and never contain a file's name."""
import logging
import re
import uuid
from functools import lru_cache

import httpx

from app import config
from app.database import postgres

FILES_DIR = config.BASE_DIR / "data" / "files"
BUCKET = "library"
TRIES = 3
log = logging.getLogger("uvicorn.error")


class StorageError(Exception):
    """Never contains the key or a file's contents."""


def new_path(student_id):
    return f"{int(student_id)}/{uuid.uuid4().hex}"


def save(path, data):
    if not in_supabase():
        target = FILES_DIR / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return
    # The overwrite setting lets a repeated try succeed. Paths are random, so nothing is lost
    request("POST", f"object/{BUCKET}/{path}", content=data, headers={
        "Content-Type": "application/octet-stream", "x-upsert": "true"})


def read(path):
    if not in_supabase():
        return (FILES_DIR / path).read_bytes()
    return request("GET", f"object/authenticated/{BUCKET}/{path}").content


def delete(path):
    if not in_supabase():
        (FILES_DIR / path).unlink(missing_ok=True)
        return
    request("DELETE", f"object/{BUCKET}/{path}", missing_ok=True)


def discard(path):
    """Delete a file whose record is already gone. A failure only leaves an unused file."""
    try:
        delete(path)
    except (StorageError, OSError) as error:
        log.warning("Unused file %s could not be deleted: %s", path, error)


# ---- Supabase ----

def in_supabase():
    return bool(config.SUPABASE_SECRET_KEY)


def project_url():
    """The project's address, worked out from the name in the database login."""
    match = re.match(r"postgres(?:ql)?://[^:/@]+?\.([a-z0-9]+):", postgres.address("APP_DATABASE_URL"))
    if not match:
        raise StorageError("APP_DATABASE_URL is not a Supabase address")
    return f"https://{match[1]}.supabase.co"


@lru_cache(maxsize=1)
def client():
    key = config.SUPABASE_SECRET_KEY
    if not key.startswith("sb_secret_"):
        raise StorageError("SUPABASE_SECRET_KEY must start with sb_secret_")
    return httpx.Client(base_url=project_url() + "/storage/v1/", timeout=60,
                        headers={"apikey": key})


def request(method, url, missing_ok=False, **options):
    """Call Supabase. Tries again after a connection problem or a fault on their side."""
    for attempt in range(1, TRIES + 1):
        try:
            response = client().request(method, url, **options)
        except httpx.TransportError as error:
            problem = type(error).__name__
        else:
            if response.is_success or (missing_ok and is_missing(response)):
                return response
            problem = f"status {response.status_code}"
            if response.status_code < 500 and response.status_code != 429:
                break
        if attempt < TRIES:
            log.warning("File storage: %s, trying again", problem)
    raise StorageError(f"File storage refused {method}: {problem}")


def is_missing(response):
    """Supabase reports a missing file as 404, or as 400 with 404 inside."""
    if response.status_code == 404:
        return True
    try:
        return response.status_code == 400 and str(response.json().get("statusCode")) == "404"
    except ValueError:
        return False
