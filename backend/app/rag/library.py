import logging
from pathlib import Path

from psycopg.errors import UniqueViolation

from app import storage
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


def kind_of(name):
    return Path(name).suffix.lower().lstrip(".")


def list_files(student_id, subject_id=None):
    """Files of one subject, or of every subject of the student in order of its name."""
    files = [{k: d[k] for k in ("name", "kind", "size", "subject_id")}
             for d in db.list_documents(student_id, subject_id)]
    if subject_id is None:
        place = {s["id"]: n for n, s in enumerate(db.list_subjects(student_id))}
        files.sort(key=lambda f: place.get(f["subject_id"], len(place)))
    return files


def files_of(student_id, subject_id):
    return list_files(student_id, subject_id)


def _find(student_id, subject_id, name):
    """Names that differ only in capital letters count as the same file."""
    return next((d for d in db.list_documents(student_id, subject_id)
                 if d["name"].casefold() == name.casefold()), None)


def add_file(student_id, subject_id, name, data):
    kind = kind_of(name)
    if kind not in TYPES:
        return False, f"{name}: use a PDF, Word, text or Markdown file"
    if _find(student_id, subject_id, name):
        return False, f"{name} is already in this subject"
    try:
        pages = ingest.read_pages(kind, data)
        if not any(pages):
            raise RuleError("no readable text (is it a scanned PDF?)")
        chunks = retriever.embed_pages(pages)
    except Exception as error:
        reason = error if isinstance(error, RuleError) else "the file could not be read"
        if reason is not error:
            log.warning("A file could not be read: %s", type(error).__name__)
        return False, f"Could not add {name}: {reason}"
    path = storage.new_path(student_id)
    storage.save(path, data)
    try:
        db.add_document(student_id, subject_id, name, kind, len(data), path, chunks)
    except BaseException as error:
        storage.discard(path)
        if isinstance(error, UniqueViolation):      # added by another request meanwhile
            return False, f"{name} is already in this subject"
        raise
    return True, f"Added {name}"


def remove_file(student_id, subject_id, name):
    document = _find(student_id, subject_id, name)
    if document and db.delete_document(student_id, document["id"]):
        storage.discard(document["storage_path"])


def move_file(student_id, from_id, to_id, name):
    document = _find(student_id, from_id, name)
    if document is None:
        return False, f"{name} is no longer there"
    taken = False, f"{name} is already in that subject"
    if _find(student_id, to_id, name):
        return taken
    try:
        db.move_document(student_id, document["id"], to_id)
    except UniqueViolation:
        return taken
    return True, f"Moved {name}"


def delete_subject(student_id, subject_id):
    documents = db.list_documents(student_id, subject_id)
    if not db.delete_subject(student_id, subject_id):
        return False
    for document in documents:
        storage.discard(document["storage_path"])
    return True
