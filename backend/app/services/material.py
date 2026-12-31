"""Study material and the notes written from it."""
import unicodedata
from pathlib import Path

from app.core.errors import RuleError
from app.database import db
from app.rag import library

TITLE_LENGTH = 80


def clean_name(text):
    # Marks (M) are parts of letters, such as the vowel signs of Telugu and Hindi
    return "".join(c for c in text if c.isalnum() or c in " -_"
                   or unicodedata.category(c).startswith("M")).strip()


def pasted_file(title, text):
    """Turn pasted notes into a (file name, data) pair for the library."""
    name = clean_name(title)
    if not (name and text.strip()):
        raise RuleError("Enter a title and some notes")
    return name + ".txt", text.encode("utf-8")


def file_names(student_id, subject_id=None):
    return sorted({f["name"] for f in library.list_files(student_id, subject_id)})


def scope_of(student_id, subject_id):
    """The subject to search, or None (every subject) if it has no files."""
    return subject_id if library.list_files(student_id, subject_id) else None


def notes_title(topic, sources):
    return (topic.strip() or ", ".join(Path(s).stem for s in sources))[:TITLE_LENGTH]


def notes_file_name(title):
    return (clean_name(title) or "notes") + ".md"


def saved_notes_on(student_id, topic):
    """The latest saved notes on a topic, or None."""
    title = topic[:TITLE_LENGTH].casefold()
    return next((n for n in db.get_notes(student_id) if n["title"].casefold() == title), None)


def save_notes(student_id, title, content, subject_id=None):
    return db.save_note(student_id, title[:TITLE_LENGTH], content, subject_id)
