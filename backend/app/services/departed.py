"""Deletes the private study data of students whose account has been off for 90 days.

The database decides who is due. Marks and other official records stay."""
import logging

from app import storage
from app.database import db

log = logging.getLogger("uvicorn.error")


def erase_due():
    """Returns how many students' data was deleted. One failure does not stop the others."""
    erased = last = 0
    while True:
        try:
            with db.get_connection() as conn:
                due = conn.execute("SELECT * FROM app.next_departed(%s)", (last,)).fetchone()
                if due is None:
                    return erased
                last = due["student"]
                # Files first: if one cannot be deleted, the records stay and it is tried again
                for path in due["files"]:
                    storage.delete(path)
                conn.execute("SELECT app.erase_private_study(%s)", (last,))
            erased += 1
        except (storage.StorageError, OSError) as error:
            log.warning("The study data of account %s could not be deleted yet: %s", last, error)
