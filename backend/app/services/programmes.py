"""What students register for. The website calls a programme a course, and its courses subjects."""
from psycopg.errors import (CheckViolation, ForeignKeyViolation, InsufficientPrivilege,
                            UniqueViolation)

from app.core.errors import NotFound, RuleError
from app.database import db
from app.services import courses

PROGRAMME = ("SELECT p.id, p.name, p.open, "
             "(SELECT count(*) FROM app.programme_courses x WHERE x.programme_id = p.id) AS subjects, "
             "(SELECT count(*) FROM app.registrations r WHERE r.programme_id = p.id) AS students "
             "FROM app.programmes p")
SAME_NAME = "There is already a course with this name."


# ---- Administrators ----

def every(admin_id):
    with db.get_connection(admin_id) as conn:
        return conn.execute(f"{PROGRAMME} ORDER BY lower(p.name), p.id").fetchall()


def _details(conn, programme_id):
    found = conn.execute(f"{PROGRAMME} WHERE p.id = %s", (programme_id,)).fetchone()
    if found is None:
        raise NotFound("Course")
    subjects = conn.execute(
        f"{courses.COURSE} JOIN app.programme_courses x ON x.course_id = c.id "
        "WHERE x.programme_id = %s ORDER BY lower(c.name), c.id", (programme_id,)).fetchall()
    people = conn.execute(
        "SELECT u.id, u.name, u.email, u.role, u.active, s.roll_number FROM app.registrations r "
        "JOIN app.users u ON u.id = r.student_id JOIN app.student_profiles s ON s.user_id = u.id "
        "WHERE r.programme_id = %s ORDER BY s.roll_number NULLS LAST, lower(u.name), u.id",
        (programme_id,)).fetchall()
    return {**found, "subject_list": subjects, "people": people}


def get(admin_id, programme_id):
    with db.get_connection(admin_id) as conn:
        return _details(conn, programme_id)


def create(admin_id, name, open):
    try:
        with db.get_connection(admin_id) as conn:
            made = conn.execute("INSERT INTO app.programmes (institution_id, name, open) VALUES "
                                "(app.my_institution(), %s, %s) RETURNING id", (name, open)).fetchone()
            return _details(conn, made["id"])
    except UniqueViolation:
        raise RuleError(SAME_NAME) from None


def change(admin_id, programme_id, name, open):
    try:
        with db.get_connection(admin_id) as conn:
            conn.execute("UPDATE app.programmes SET name = %s, open = %s WHERE id = %s",
                         (name, open, programme_id))
            return _details(conn, programme_id)
    except UniqueViolation:
        raise RuleError(SAME_NAME) from None


def delete(admin_id, programme_id):
    """Its subjects stay."""
    try:
        with db.get_connection(admin_id) as conn:
            _details(conn, programme_id)
            conn.execute("DELETE FROM app.programmes WHERE id = %s", (programme_id,))
    except ForeignKeyViolation:
        raise RuleError("Students have registered for this course, so it stays. "
                        "You can close its registration instead.") from None


def _add_subject(conn, programme_id, course_id):
    """Students who already registered get the new subject too."""
    conn.execute("INSERT INTO app.programme_courses (institution_id, programme_id, course_id) "
                 "VALUES (app.my_institution(), %s, %s) ON CONFLICT DO NOTHING",
                 (programme_id, course_id))
    conn.execute("INSERT INTO app.enrolments (institution_id, course_id, student_id) "
                 "SELECT r.institution_id, %s, r.student_id FROM app.registrations r "
                 "WHERE r.programme_id = %s ON CONFLICT DO NOTHING", (course_id, programme_id))
    return _details(conn, programme_id)


def new_subject(admin_id, programme_id, code, name, term=""):
    with db.transaction():
        get(admin_id, programme_id)
        made = courses.create(admin_id, code, name, term)
        with db.get_connection(admin_id) as conn:
            return _add_subject(conn, programme_id, made["id"])


def add_subject(admin_id, programme_id, course_id):
    with db.get_connection(admin_id) as conn:
        _details(conn, programme_id)
        courses._find(conn, course_id)
        return _add_subject(conn, programme_id, course_id)


def remove_subject(admin_id, programme_id, course_id):
    """The subject itself and the students in it stay."""
    with db.get_connection(admin_id) as conn:
        conn.execute("DELETE FROM app.programme_courses WHERE programme_id = %s AND course_id = %s",
                     (programme_id, course_id))
        return _details(conn, programme_id)


def add_students(admin_id, programme_id, emails):
    """Register students, with every subject. Returns the course and what went wrong."""
    problems = []
    with db.get_connection(admin_id) as conn:
        _details(conn, programme_id)
        for email in dict.fromkeys(emails):
            person = conn.execute("SELECT id, role FROM app.users WHERE email = %s",
                                  (email,)).fetchone()
            if person is None:
                problems.append({"email": email, "message": "There is no account with this address."})
            elif person["role"] != "student":
                problems.append({"email": email, "message": "Only students join a course. "
                                                            "Add faculty to its subjects."})
            else:
                conn.execute("INSERT INTO app.registrations (institution_id, programme_id, student_id) "
                             "VALUES (app.my_institution(), %s, %s) ON CONFLICT DO NOTHING",
                             (programme_id, person["id"]))
                conn.execute("INSERT INTO app.enrolments (institution_id, course_id, student_id) "
                             "SELECT x.institution_id, x.course_id, %s FROM app.programme_courses x "
                             "WHERE x.programme_id = %s ON CONFLICT DO NOTHING",
                             (person["id"], programme_id))
        return {"programme": _details(conn, programme_id), "problems": problems}


def remove_student(admin_id, programme_id, student_id):
    """Also takes them out of its subjects, except those of another course they registered for."""
    try:
        with db.get_connection(admin_id) as conn:
            conn.execute("DELETE FROM app.registrations WHERE programme_id = %s AND student_id = %s",
                         (programme_id, student_id))
            conn.execute("""
                DELETE FROM app.enrolments e USING app.programme_courses x
                WHERE x.programme_id = %(p)s AND x.course_id = e.course_id AND e.student_id = %(s)s
                    AND NOT EXISTS (
                        SELECT 1 FROM app.programme_courses o JOIN app.registrations r USING (programme_id)
                        WHERE o.course_id = e.course_id AND r.student_id = %(s)s)""",
                         {"p": programme_id, "s": student_id})
            return _details(conn, programme_id)
    except ForeignKeyViolation:
        raise RuleError("This student has marks, work or attendance in this course, "
                        "so they stay in it.") from None


# ---- Students ----

def offered(student_id):
    """Courses that are open for registration, and those the student already registered for."""
    found = {}
    with db.get_connection(student_id) as conn:
        for row in conn.execute("SELECT * FROM app.offered_programmes()"):
            programme = found.setdefault(row["id"], {
                **{k: row[k] for k in ("id", "name", "open", "registered")}, "subjects": []})
            programme["subjects"].append({"id": row["course_id"], "code": row["code"], "term": row["term"],
                                          "name": row["course_name"], "enrolled": row["enrolled"]})
    return list(found.values())


def register(student_id, programme_id, subject_ids):
    try:
        with db.get_connection(student_id) as conn:
            conn.execute("SELECT app.register(%s, %s::bigint[])", (programme_id, subject_ids))
    except InsufficientPrivilege:
        raise RuleError("Registration for this course is closed.") from None
    except CheckViolation:
        raise RuleError("The subjects of this course have changed. Open the page again.") from None
    return offered(student_id)
