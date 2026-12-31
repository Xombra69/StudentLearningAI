import shutil
import uuid
from typing import Annotated

from fastapi import APIRouter, File, Response, UploadFile

from app import config
from app.api.subjects import find
from app.core.errors import NotFound, RuleError
from app.core.identity import Student
from app.rag import library
from app.schemas import Job, LibraryFile, MoveFile, PastedNotes, RecordId
from app.services import jobs, material, subjects

router = APIRouter(tags=["Library"])
MAX_FILES = 5


def existing(student, subject_id, name):
    """Only names that are really in the subject are accepted, never a path."""
    find(student, subject_id)
    if name not in {f["name"] for f in library.files_of(student["id"], subject_id)}:
        raise NotFound("File")


def queue(student, subject_id, files):
    """Keep the files aside and let the worker read them."""
    job_id = uuid.uuid4().hex
    folder = config.UPLOAD_DIR / job_id
    folder.mkdir(parents=True)
    try:
        for number, (_, data) in enumerate(files, start=1):
            (folder / str(number)).write_bytes(data)
        return jobs.create(student["id"], "files", {
            "subject_id": subject_id, "names": [name for name, _ in files]},
            uses_ai=False, job_id=job_id)
    except Exception:
        shutil.rmtree(folder, ignore_errors=True)
        raise


@router.get("/files", response_model=list[LibraryFile])
def list_files(student: Student, subject_id: RecordId | None = None):
    if subject_id is not None:
        find(student, subject_id)
    return library.list_files(student["id"], subject_id)


@router.post("/subjects/{subject_id}/files", response_model=Job, status_code=202)
def upload_files(student: Student, subject_id: RecordId,
                 files: Annotated[list[UploadFile], File()]):
    """Up to 5 PDF, Word, text or Markdown files of 10 MB each."""
    find(student, subject_id)
    if len(files) > MAX_FILES:
        raise RuleError(f"Add up to {MAX_FILES} files at a time.")
    ready, total = [], 0
    for file in files:
        name = file.filename or ""
        data = file.file.read(library.MAX_FILE + 1)
        library.check_file(student["id"], name, len(data), total)
        total += len(data)
        ready.append((name, data))
    return queue(student, subject_id, ready)


@router.post("/subjects/{subject_id}/pasted-notes", response_model=Job, status_code=202)
def paste_notes(student: Student, subject_id: RecordId, notes: PastedNotes):
    find(student, subject_id)
    name, data = material.pasted_file(notes.title, notes.text)
    library.check_file(student["id"], name, len(data))
    return queue(student, subject_id, [(name, data)])


@router.post("/subjects/{subject_id}/files/{name}/move", status_code=204)
def move_file(student: Student, subject_id: RecordId, name: str, move: MoveFile):
    existing(student, subject_id, name)
    find(student, move.to_subject_id)
    moved, message = library.move_file(student["id"], subject_id, move.to_subject_id, name)
    if not moved:
        raise RuleError(message)
    return Response(status_code=204)


@router.delete("/subjects/{subject_id}/files/{name}", status_code=204)
def remove_file(student: Student, subject_id: RecordId, name: str):
    existing(student, subject_id, name)
    library.remove_file(student["id"], subject_id, name)
    return Response(status_code=204)


@router.delete("/subjects/{subject_id}", status_code=204, tags=["Subjects"])
def delete_subject(student: Student, subject_id: RecordId):
    """Delete a subject and its files. Tasks and quiz history are kept. Works only for one that
    the student made: the others belong to their course."""
    if find(student, subject_id)["enrolled"]:
        raise RuleError(subjects.FROM_COLLEGE)
    if not library.delete_subject(student["id"], subject_id):
        raise NotFound("Subject")
    return Response(status_code=204)
