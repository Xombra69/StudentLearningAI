"""Accounts, managed by administrators. The database makes sure that an administrator only
reaches their own institution, and that at least one administrator stays active."""
import logging

from psycopg.errors import CheckViolation, UniqueViolation

from app import firebase
from app.core.errors import NotFound, RuleError
from app.database import db
from app.services import photos

log = logging.getLogger("uvicorn.error")
PROFILES = {"student": "student_profiles", "faculty": "faculty_profiles"}
DETAILS = {"student": ("programme", "year", "roll_number"), "faculty": ("department",)}
INDIA_DATE = "(({}) AT TIME ZONE interval '5 hours 30 minutes')::date"
PERSON = ("SELECT * FROM (SELECT u.id, u.name, u.email, u.role, u.active, "
          "u.firebase_uid IS NOT NULL AS can_sign_in, coalesce(s.programme, '') AS programme, "
          "s.year, s.roll_number, coalesce(f.department, '') AS department, "
          "(SELECT o.id FROM app.profile_photos o WHERE o.student_id = u.id) AS photo, "
          f"CASE WHEN u.role = 'student' AND u.erased_at IS NULL THEN "
          f"{INDIA_DATE.format('u.deactivated_at + app.keep_private_study()')} END AS erase_on, "
          f"{INDIA_DATE.format('u.erased_at')} AS erased_on FROM app.users u "
          "LEFT JOIN app.student_profiles s ON s.user_id = u.id "
          "LEFT JOIN app.faculty_profiles f ON f.user_id = u.id) people")


def signed_in(uid):
    """The active person with this Firebase ID, or None."""
    with db.get_connection() as conn:
        return conn.execute("SELECT id, institution_id, role, name FROM app.sign_in(%s)",
                            (uid,)).fetchone()


def people(admin_id, role=None):
    with db.get_connection(admin_id) as conn:
        return conn.execute(f"{PERSON} WHERE %s::text IS NULL OR role = %s ORDER BY lower(name), id",
                            (role, role)).fetchall()


def _person(conn, person_id):
    person = conn.execute(f"{PERSON} WHERE id = %s", (person_id,)).fetchone()
    if person is None:
        raise NotFound("Person")
    return person


def remove_photo(admin_id, person_id):
    with db.get_connection(admin_id) as conn:
        _person(conn, person_id)
        photos.remove(admin_id, person_id)
        return _person(conn, person_id)


def _uid(conn, person_id):
    return conn.execute("SELECT firebase_uid FROM app.users WHERE id = %s",
                        (person_id,)).fetchone()["firebase_uid"]


def add(admin_id, name, email, role, **details):
    """Create an account and email a link for choosing a password."""
    try:
        with db.get_connection(admin_id) as conn:
            # Saved first: if the address is in use, Firebase is never asked
            person_id = conn.execute(
                "INSERT INTO app.users (institution_id, name, email, role) "
                "VALUES (app.my_institution(), %s, %s, %s) RETURNING id",
                (name, email, role)).fetchone()["id"]
            # A new teacher's form may still hold a programme. It means nothing, so leave it out
            kept = {k: v for k, v in details.items() if k in DETAILS.get(role, ())}
            add_profile(conn, person_id, role, kept)
            connect(conn, person_id, email)
            person = _person(conn, person_id)
    except UniqueViolation as error:
        raise RuleError(_already_used(error)) from None
    return {**person, "email_sent": send_invitation(email)}


def _already_used(error):
    if "roll_number" in (error.diag.constraint_name or ""):
        return "Another student already has that roll number."
    return "That email address already has an account."


def add_profile(conn, person_id, role, details):
    if role in PROFILES:
        conn.execute(f"INSERT INTO app.{PROFILES[role]} (user_id, institution_id) "
                     "SELECT id, institution_id FROM app.users WHERE id = %s", (person_id,))
    save_details(conn, person_id, role, details)


def save_details(conn, person_id, role, details):
    """Save what belongs to the person's role, such as a student's roll number."""
    allowed = DETAILS.get(role, ())
    if any(value for name, value in details.items() if name not in allowed):
        raise RuleError("Only students have a programme, year and roll number, and only faculty "
                        "have a department.")
    for name in allowed:
        if name in details:
            value = details[name]
            if name != "year":      # an empty roll number is no roll number
                value = (value or None) if name == "roll_number" else (value or "")
            conn.execute(f"UPDATE app.{PROFILES[role]} SET {name} = %s WHERE user_id = %s",
                         (value, person_id))


def connect(conn, person_id, email):
    """Give a person in our database an account in Firebase."""
    uid = firebase.create_account(email)
    try:
        conn.execute("UPDATE app.users SET firebase_uid = %s WHERE id = %s", (uid, person_id))
    except BaseException:
        firebase.delete_account(uid)
        raise


def send_invitation(email):
    """Returns False if the email could not be sent. The account still exists."""
    try:
        firebase.send_password_email(email)
        return True
    except firebase.FirebaseError as error:
        log.warning("A password email could not be sent: %s", error)
        return False


def invite_again(admin_id, person_id):
    with db.get_connection(admin_id) as conn:
        person = _person(conn, person_id)
    if not (person["active"] and person["can_sign_in"]):
        raise RuleError("This person cannot sign in, so no email was sent.")
    if not send_invitation(person["email"]):
        raise RuleError("The email could not be sent. Try again in a few minutes.")


def change(admin_id, person_id, name=None, active=None, **details):
    """Correct someone's details, or switch their account off or on. It works on their next request."""
    try:
        with db.get_connection(admin_id) as conn:
            before = _person(conn, person_id)
            uid = _uid(conn, person_id)     # read first: a person switched off sees nothing
            conn.execute("UPDATE app.users SET name = coalesce(%s, name), "
                         "active = coalesce(%s, active) WHERE id = %s", (name, active, person_id))
            save_details(conn, person_id, before["role"], details)
            if uid and active is not None and active != before["active"]:
                try:
                    firebase.set_disabled(uid, not active)
                except firebase.FirebaseError as error:
                    if active:
                        raise
                    # Our own database already refuses them
                    log.warning("An account could not be disabled in Firebase: %s", error)
            if admin_id == person_id:
                # Someone who switched their own account off can no longer read it
                return {**before, "name": name or before["name"],
                        "active": before["active"] if active is None else active}
            return _person(conn, person_id)
    except UniqueViolation as error:
        raise RuleError(_already_used(error)) from None
    except CheckViolation:
        raise RuleError("An institution needs at least one active administrator.") from None
