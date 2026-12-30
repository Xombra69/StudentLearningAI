"""Create the first administrator, or give a moved profile its owner's email address.

    .venv\\Scripts\\python scripts\\accounts.py admin
    .venv\\Scripts\\python scripts\\accounts.py student 137

It asks for the email address, and Firebase then emails a link for choosing a password.
Uses the administrator login of the database, so it only runs on this computer."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from psycopg.errors import UniqueViolation  # noqa: E402

from app import firebase  # noqa: E402
from app.database import postgres  # noqa: E402
from app.services import accounts  # noqa: E402


def ask(question):
    answer = input(question + ": ").strip()
    return answer or sys.exit("Nothing was changed.")


def ask_email():
    email = ask("Email address").lower()
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@.]+", email):
        sys.exit("That is not an email address. Nothing was changed.")
    return email


def add_admin(conn):
    institutions = conn.execute("SELECT id, name FROM app.institutions ORDER BY id").fetchall()
    if not institutions:
        institutions = conn.execute("INSERT INTO app.institutions (name) VALUES (%s) "
                                    "RETURNING id, name", (ask("Name of the college"),)).fetchall()
    if len(institutions) > 1:
        for row in institutions:
            print(f"  {row['id']}: {row['name']}")
        chosen = ask("Number of the institution")
        institutions = [r for r in institutions if str(r["id"]) == chosen]
    if not institutions:
        sys.exit("There is no such institution.")
    print(f"New administrator of: {institutions[0]['name']}")
    name, email = ask("Full name"), ask_email()
    person = conn.execute("INSERT INTO app.users (institution_id, name, email, role) "
                          "VALUES (%s, %s, %s, 'admin') RETURNING id",
                          (institutions[0]["id"], name, email)).fetchone()["id"]
    return person, email


def link_student(conn, student_id):
    student = conn.execute("SELECT id, name, firebase_uid FROM app.users "
                           "WHERE id = %s AND role = 'student'", (student_id,)).fetchone()
    if student is None:
        sys.exit("There is no student with that ID.")
    if student["firebase_uid"]:
        sys.exit("That profile already has an account.")
    print(f"Profile: {student['name']}")
    email = ask_email()
    conn.execute("UPDATE app.users SET email = %s WHERE id = %s", (email, student["id"]))
    return student["id"], email


def main(arguments):
    if arguments != ["admin"] and not (
            len(arguments) == 2 and arguments[0] == "student" and arguments[1].isdigit()):
        sys.exit(__doc__)
    if firebase.turn_off_sign_up():
        print("Switched off open sign-up in Firebase: only administrators create accounts.")
    if firebase.require_long_passwords():
        print(f"New passwords need at least {firebase.PASSWORD_LENGTH} characters now.")
    try:
        with postgres.connect("DATABASE_URL") as conn:
            person_id, email = (add_admin(conn) if arguments == ["admin"]
                                else link_student(conn, int(arguments[1])))
            accounts.connect(conn, person_id, email)
    except UniqueViolation:
        sys.exit("That email address already has an account. Nothing was changed.")
    if accounts.send_invitation(email):
        print("Done. Open the email from Firebase to choose a password. Check the spam folder too.")
    else:
        print("The account was created, but the email could not be sent.")


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except firebase.FirebaseError as error:
        sys.exit(f"Firebase refused this, so nothing was saved: {error}")
