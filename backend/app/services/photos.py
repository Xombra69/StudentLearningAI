"""A student's own photo as their picture. The website sends a small square copy."""
from app.core.errors import NotFound, RuleError
from app.database import db

LARGEST = 100 * 1024
MOST_PIXELS = 512
SIZES = {*range(0xC0, 0xD0)} - {0xC4, 0xC8, 0xCC}       # the parts of a JPEG that hold its size


def _size(data):
    """Width and height of a JPEG, or None. A small file can still open as a gigantic picture."""
    if not data.startswith(b"\xff\xd8\xff"):
        return None
    at = 2
    while at + 9 <= len(data) and data[at] == 0xFF:
        length = int.from_bytes(data[at + 2:at + 4])
        if data[at + 1] in SIZES:
            return int.from_bytes(data[at + 7:at + 9]), int.from_bytes(data[at + 5:at + 7])
        if length < 2:
            return None
        at += 2 + length
    return None


def save(student_id, data):
    size = _size(data)
    if len(data) > LARGEST or size is None or not all(1 <= side <= MOST_PIXELS for side in size):
        raise RuleError("This photo cannot be used. Choose another one.")
    with db.get_connection(student_id) as conn:
        # Two at the same moment wait for each other
        conn.execute("SELECT 1 FROM app.student_profiles WHERE user_id = %s FOR UPDATE", (student_id,))
        conn.execute("DELETE FROM app.profile_photos WHERE student_id = %s", (student_id,))
        conn.execute("INSERT INTO app.profile_photos (student_id, institution_id, picture) "
                     "VALUES (%s, app.my_institution(), %s)", (student_id, data))


def remove(person_id, student_id):
    """By the student, or by an administrator."""
    with db.get_connection(person_id) as conn:
        conn.execute("DELETE FROM app.profile_photos WHERE student_id = %s", (student_id,))


def read(person_id, photo_id):
    with db.get_connection(person_id) as conn:
        found = conn.execute("SELECT app.profile_photo(%s) AS picture",
                             (db.as_uuid(photo_id),)).fetchone()["picture"]
    if found is None:
        raise NotFound("Photo")
    return bytes(found)
