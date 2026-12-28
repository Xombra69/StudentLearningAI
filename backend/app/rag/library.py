import logging
import shutil
from pathlib import Path

from app.core.errors import RuleError
from app.database import db
from app.rag import ingest, retriever

TYPES = ("pdf", "docx", "txt", "md")
MAX_FILE = 10 * 1024 * 1024
MAX_TOTAL = 100 * 1024 * 1024       # per student
log = logging.getLogger("uvicorn.error")


def check_file(student_id, name, size, waiting=0):
    """Refuse a file before it is stored. waiting is the size of files in the same upload."""
    if (len(name) > 150 or name.startswith(".") or name != name.strip()
            or any(c in '<>:"/\\|?*' or not c.isprintable() for c in name)):
        raise RuleError("Rename the file using only letters, numbers, spaces, - and _.")
    if kind_of(name) not in TYPES:
        raise RuleError(f"{name}: use a PDF, Word, text or Markdown file")
    if size > MAX_FILE:
        raise RuleError(f"{name} is larger than 10 MB")
    if sum(f["size"] for f in list_files(student_id)) + waiting + size > MAX_TOTAL:
        raise RuleError("Your library is full (100 MB). Remove some files first.")


def kind_of(path):
    return Path(path).suffix.lower().lstrip(".")


def files_of(student_id, subject_id):
    folder = ingest.subject_dir(student_id, subject_id)
    if not folder.exists():
        return []
    files = [{"name": p.name, "kind": kind_of(p), "size": p.stat().st_size,
              "subject_id": subject_id}
             for p in folder.iterdir() if kind_of(p) in TYPES]
    return sorted(files, key=lambda f: f["name"].casefold())


def list_files(student_id, subject_id=None):
    """Files of one subject, or of every subject of the student."""
    ids = ([subject_id] if subject_id is not None
           else [s["id"] for s in db.list_subjects(student_id)])
    return [f for sid in ids for f in files_of(student_id, sid)]


def add_file(student_id, subject_id, name, data):
    with retriever.changing:
        return _add_file(student_id, subject_id, name, data)


def _add_file(student_id, subject_id, name, data):
    folder = ingest.subject_dir(student_id, subject_id)
    path = folder / Path(name).name
    if kind_of(path) not in TYPES:
        return False, f"{path.name}: use a PDF, Word, text or Markdown file"
    if path.exists():
        return False, f"{path.name} is already in this subject"
    folder.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    try:
        if not any(p["text"] for p in ingest.load_pages(student_id, subject_id)
                   if p["source"] == path.name):
            raise RuleError("no readable text (is it a scanned PDF?)")
        retriever.build_index(student_id)
    except Exception as error:
        path.unlink(missing_ok=True)
        reason = error if isinstance(error, RuleError) else "the file could not be read"
        if reason is not error:
            log.warning("A file could not be read: %s", type(error).__name__)
        return False, f"Could not add {path.name}: {reason}"
    return True, f"Added {path.name}"


def remove_file(student_id, subject_id, name):
    with retriever.changing:
        (ingest.subject_dir(student_id, subject_id) / Path(name).name).unlink(missing_ok=True)
        retriever.build_index(student_id)


def move_file(student_id, from_id, to_id, name):
    name = Path(name).name
    source = ingest.subject_dir(student_id, from_id) / name
    target = ingest.subject_dir(student_id, to_id) / name
    with retriever.changing:
        if target.exists():
            return False, f"{name} is already in that subject"
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(source), target)
        retriever.build_index(student_id)
    return True, f"Moved {name}"


def delete_subject(student_id, subject_id):
    with retriever.changing:
        if not db.delete_subject(student_id, subject_id):
            return False
        shutil.rmtree(ingest.subject_dir(student_id, subject_id), ignore_errors=True)
        retriever.build_index(student_id)
    return True


def migrate_legacy():
    """Move the old shared library to the first profile, subject 'General'."""
    legacy = ingest.LEGACY_DIR
    students = db.list_students()
    if not legacy.exists() or not students:
        return
    files = [p for p in legacy.iterdir() if p.is_file() and kind_of(p) in TYPES]
    if not files:
        return
    owner = students[0]["id"]
    subject_id = db.get_or_create_subject(owner, "General")
    folder = ingest.subject_dir(owner, subject_id)
    folder.mkdir(parents=True, exist_ok=True)
    moved = 0
    for path in files:
        if not (folder / path.name).exists():
            shutil.move(str(path), folder / path.name)
            moved += 1
    if moved:
        ingest.LEGACY_INDEX.unlink(missing_ok=True)
        try:
            retriever.build_index(owner)
        except Exception:
            pass  # the first search will build the index instead
