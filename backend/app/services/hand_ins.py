"""Work that students hand in for an assignment: photos, PDF or Word files.

The database checks the deadline, and decides who may open a file: the student and the faculty
of that course."""
import io
import json
import zipfile
from pathlib import Path

from psycopg.errors import CheckViolation, InsufficientPrivilege, ObjectInUse

from app import storage
from app.core.errors import NotFound, RuleError
from app.database import db
from app.services.material import clean_name

MOST_FILES = 10
MAX_FILE = 10 * 1024 * 1024
MAX_TOGETHER = 25 * 1024 * 1024
TYPES = {"jpg": "image/jpeg", "png": "image/png", "pdf": "application/pdf",
         "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"}


def kind_of(data):
    """Looks at the contents, because a name can say anything."""
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"%PDF-"):
        return "pdf"
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as inside:
            return "docx" if "word/document.xml" in inside.namelist() else None
    except zipfile.BadZipFile:
        return None


def check(files):
    """Turns (name, data) pairs into records with a safe name."""
    if not 1 <= len(files) <= MOST_FILES:
        raise RuleError(f"Hand in 1 to {MOST_FILES} files.")
    if sum(len(data) for _, data in files) > MAX_TOGETHER:
        raise RuleError("Together these files are too large. The limit is 25 MB.")
    ready = []
    for number, (name, data) in enumerate(files, start=1):
        if len(data) > MAX_FILE:
            raise RuleError(f"File {number} is larger than 10 MB.")
        kind = kind_of(data)
        if kind is None:
            raise RuleError(f"File {number} is not a photo (JPG or PNG), PDF or Word (.docx) file.")
        ready.append({"name": f"{clean_name(Path(name).stem)[:100] or f'File {number}'}.{kind}",
                      "kind": kind, "size": len(data)})
    return ready


def hand_in(student_id, assignment_id, files):
    """Replaces what was handed in before. Files are (name, data) pairs."""
    with db.get_connection(student_id) as conn:
        found = conn.execute("SELECT due_at <= now() AS late FROM app.assignments WHERE id = %s",
                             (assignment_id,)).fetchone()
    if found is None:
        raise NotFound("Assignment")
    if found["late"]:
        raise RuleError("The deadline has passed. Ask your faculty if they can move it.")
    records = check(files)
    paths = []
    try:
        for record, (_, data) in zip(records, files):
            paths.append(storage.new_path(student_id))
            storage.save(paths[-1], data)
            record["path"] = paths[-1]
        with db.get_connection(student_id) as conn:
            old = [r["hand_in"] for r in conn.execute("SELECT app.hand_in(%s, %s::jsonb)",
                                                      (assignment_id, json.dumps(records)))]
    except BaseException as error:
        for path in paths:
            storage.discard(path)
        if isinstance(error, ObjectInUse):
            raise RuleError("Your faculty has already marked this work, so it cannot be replaced.") from None
        if isinstance(error, InsufficientPrivilege | CheckViolation):
            raise RuleError("This assignment is closed, so your files were not handed in.") from None
        if isinstance(error, storage.StorageError):
            raise RuleError("Your files could not be stored. Nothing was handed in. Try again.") from None
        raise
    for path in old:
        storage.discard(path)


def read(person_id, file_id):
    """Returns the record and the contents."""
    with db.get_connection(person_id) as conn:
        found = conn.execute("SELECT name, kind, storage_path FROM app.submission_files WHERE id = %s",
                             (db.as_uuid(file_id),)).fetchone()
    if found is None:
        raise NotFound("File")
    try:
        return found, storage.read(found["storage_path"])
    except (storage.StorageError, OSError):
        raise RuleError("This file cannot be opened right now. Try again soon.") from None
