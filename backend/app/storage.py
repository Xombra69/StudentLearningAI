"""Where uploaded files are kept: for now, a private folder on this computer.

Everything else uses only save, read and delete, so moving to Supabase's private storage
changes nothing but this file. Paths are made here and never contain a file's name."""
import uuid

from app.config import BASE_DIR

FILES_DIR = BASE_DIR / "data" / "files"


def new_path(student_id):
    return f"{int(student_id)}/{uuid.uuid4().hex}"


def save(path, data):
    target = FILES_DIR / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)


def read(path):
    return (FILES_DIR / path).read_bytes()


def delete(path):
    (FILES_DIR / path).unlink(missing_ok=True)
