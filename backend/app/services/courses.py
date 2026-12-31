"""Courses, which the website calls subjects: who and studies them, and their exams. For administrators.

The database makes sure that an administrator only reaches their own institution."""
from psycopg.errors import CheckViolation, ForeignKeyViolation, UniqueViolation

from app.core.errors import NotFound, RuleError
from app.database import db

# Which table links a course to people of each role
MEMBERS = {"student": ("enrolments", "student_id"), "faculty": ("course_faculty", "faculty_id")}
COURSE = ("SELECT c.id, c.code, c.name, c.term, "
          "(SELECT count(*) FROM app.enrolments e WHERE e.course_id = c.id) AS students, "
          "(SELECT count(*) FROM app.course_faculty f WHERE f.course_id = c.id) AS faculty "
          "FROM app.courses c")
EXAM = "SELECT id, name, type, exam_date, max_marks FROM app.exams"
SAME_COURSE = "There is already a subject with this code and term."
SAME_EXAM = "This subject already has an exam with this name."


def every(admin_id):
    with db.get_connection(admin_id) as conn:
        return conn.execute(f"{COURSE} ORDER BY lower(c.code), c.term DESC, c.id").fetchall()


def _find(conn, course_id):
    course = conn.execute(f"{COURSE} WHERE c.id = %s", (course_id,)).fetchone()
    if course is None:
        raise NotFound("Subject")
    return course


def _details(conn, course_id):
    course = _find(conn, course_id)
    people = conn.execute(
        "SELECT u.id, u.name, u.email, u.role, u.active, s.roll_number FROM app.users u "
        "LEFT JOIN app.student_profiles s ON s.user_id = u.id "
        "WHERE u.id IN (SELECT student_id FROM app.enrolments WHERE course_id = %(id)s "
        "UNION SELECT faculty_id FROM app.course_faculty WHERE course_id = %(id)s) "
        "ORDER BY u.role, lower(u.name), u.id", {"id": course_id}).fetchall()
    exams = conn.execute(f"{EXAM} WHERE course_id = %s ORDER BY exam_date NULLS LAST, id",
                         (course_id,)).fetchall()
    return {**course, "people": people, "exams": exams}


def get(admin_id, course_id):
    with db.get_connection(admin_id) as conn:
        return _details(conn, course_id)


def create(admin_id, code, name, term=""):
    try:
        with db.get_connection(admin_id) as conn:
            course = conn.execute(
                "INSERT INTO app.courses (institution_id, code, name, term) "
                "VALUES (app.my_institution(), %s, %s, %s) RETURNING id", (code, name, term)).fetchone()
            return _details(conn, course["id"])
    except UniqueViolation:
        raise RuleError(SAME_COURSE) from None


def change(admin_id, course_id, code, name, term):
    try:
        with db.get_connection(admin_id) as conn:
            conn.execute("UPDATE app.courses SET code = %s, name = %s, term = %s WHERE id = %s",
                         (code, name, term, course_id))
            return _details(conn, course_id)
    except UniqueViolation:
        raise RuleError(SAME_COURSE) from None


def delete(admin_id, course_id):
    """Only an empty course, so that nobody's records can disappear with it."""
    try:
        with db.get_connection(admin_id) as conn:
            _find(conn, course_id)
            conn.execute("DELETE FROM app.courses WHERE id = %s", (course_id,))
    except ForeignKeyViolation:
        raise RuleError("This subject is in use. Remove its people, exams and announcements first.") from None


# ---- People of a course ----

def add_people(admin_id, course_id, emails):
    """Students are enrolled and faculty teach it. Returns the course and what went wrong."""
    problems = []
    with db.get_connection(admin_id) as conn:
        _find(conn, course_id)
        for email in dict.fromkeys(emails):
            person = conn.execute("SELECT id, role FROM app.users WHERE email = %s",
                                  (email,)).fetchone()
            if person is None:
                problems.append({"email": email, "message": "There is no account with this address."})
            elif person["role"] not in MEMBERS:
                problems.append({"email": email, "message": "Administrators do not join subjects."})
            else:
                table, column = MEMBERS[person["role"]]
                conn.execute(f"INSERT INTO app.{table} (institution_id, course_id, {column}) "
                             "VALUES (app.my_institution(), %s, %s) ON CONFLICT DO NOTHING",
                             (course_id, person["id"]))
        return {"course": _details(conn, course_id), "problems": problems}


def remove_person(admin_id, course_id, person_id):
    try:
        with db.get_connection(admin_id) as conn:
            _find(conn, course_id)
            for table, column in MEMBERS.values():
                conn.execute(f"DELETE FROM app.{table} WHERE course_id = %s AND {column} = %s",
                             (course_id, person_id))
            return _details(conn, course_id)
    except ForeignKeyViolation:
        raise RuleError("This student has marks, work or attendance in this subject, so they stay in it.") from None


# ---- Exams ----

def add_exam(admin_id, course_id, name, type, max_marks, exam_date=None):
    try:
        with db.get_connection(admin_id) as conn:
            _find(conn, course_id)
            conn.execute("INSERT INTO app.exams (institution_id, course_id, name, type, max_marks, "
                         "exam_date) VALUES (app.my_institution(), %s, %s, %s, %s, %s)",
                         (course_id, name, type, max_marks, exam_date))
            return _details(conn, course_id)
    except UniqueViolation:
        raise RuleError(SAME_EXAM) from None


def _course_of(conn, exam_id):
    exam = conn.execute("SELECT course_id FROM app.exams WHERE id = %s", (exam_id,)).fetchone()
    if exam is None:
        raise NotFound("Exam")
    return exam["course_id"]


def change_exam(admin_id, exam_id, name, type, max_marks, exam_date=None):
    try:
        with db.get_connection(admin_id) as conn:
            course_id = _course_of(conn, exam_id)
            conn.execute("UPDATE app.exams SET name = %s, type = %s, max_marks = %s, exam_date = %s "
                         "WHERE id = %s", (name, type, max_marks, exam_date, exam_id))
            return _details(conn, course_id)
    except UniqueViolation:
        raise RuleError(SAME_EXAM) from None
    except CheckViolation:
        raise RuleError("Some students already have more marks than this.") from None


def delete_exam(admin_id, exam_id):
    try:
        with db.get_connection(admin_id) as conn:
            course_id = _course_of(conn, exam_id)
            conn.execute("DELETE FROM app.exams WHERE id = %s", (exam_id,))
            return _details(conn, course_id)
    except ForeignKeyViolation:
        raise RuleError("Marks were already entered for this exam, so it stays.") from None
