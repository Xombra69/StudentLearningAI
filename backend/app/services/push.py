"""Push messages. The notification itself is already saved, so one that gets lost is not serious."""
import logging
import time
from concurrent.futures import ThreadPoolExecutor

from app import firebase
from app.core.errors import NotFound, RuleError
from app.database import db

AT_ONCE = 100
RETRY_AFTER = (1, 5)        # seconds
log = logging.getLogger("uvicorn.error")


def register(student_id, device):
    with db.get_connection(student_id) as conn:
        conn.execute("SELECT app.register_device(%s)", (device,))


def remove(student_id, device):
    with db.get_connection(student_id) as conn:
        conn.execute("DELETE FROM app.device_tokens WHERE user_id = %s AND token = %s",
                     (student_id, device))


def _forget(device):
    with db.get_connection() as conn:
        conn.execute("SELECT app.forget_device(%s)", (device,))


def test(student_id, device):
    """Send a message to one of the student's own devices."""
    with db.get_connection(student_id) as conn:
        if not conn.execute("SELECT 1 FROM app.device_tokens WHERE user_id = %s AND token = %s",
                            (student_id, device)).fetchone():
            raise NotFound("Device")
    try:
        firebase.push(device, {"title": "It works", "body": "You will get reminders here.",
                               "link": "/notifications"})
    except firebase.DeadDevice:
        _forget(device)
        raise RuleError("This device is no longer registered. Turn messages off and on again.") from None


def _send(job):
    device, message = job
    for pause in (*RETRY_AFTER, None):
        try:
            firebase.push(device, message)
            return True
        except firebase.DeadDevice:
            _forget(device)
            return False
        except firebase.FirebaseError as error:
            if pause is None:
                log.warning("A push message could not be sent: %s", error)
                return False
        time.sleep(pause)       # if the first one did arrive, the same ID shows it only once


def send_waiting():
    """Send everything that is waiting. Returns how many messages went out."""
    sent = 0
    while True:
        with db.get_connection() as conn:
            taken = conn.execute("SELECT * FROM app.take_pushes(%s)", (AT_ONCE,)).fetchall()
        if not taken:
            return sent
        jobs = [(device, {"id": str(n["id"]), "title": n["title"], "body": n["body"],
                          "link": n["link"] or "/notifications"})
                for n in taken for device in n["devices"]]
        with ThreadPoolExecutor(4) as pool:
            sent += sum(pool.map(_send, jobs))
