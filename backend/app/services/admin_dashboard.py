"""The first page of administrators: the size of the institution, and what is still missing."""
from app.database import db
from app.services import institution

NAMES = 3       # how many are named. The page says how many more there are
CHANGES = 3

# What is missing, as the ID and name of everyone or everything it is about
MISSING = {
    "sign_in": "SELECT id, name FROM app.users WHERE active AND firebase_uid IS NULL",
    "faculty": "SELECT id, name FROM app.courses c WHERE NOT EXISTS "
               "(SELECT 1 FROM app.course_faculty f WHERE f.course_id = c.id)",
    "students": "SELECT id, name FROM app.courses c WHERE NOT EXISTS "
                "(SELECT 1 FROM app.enrolments e WHERE e.course_id = c.id)",
    "record": "SELECT u.id, u.name FROM app.users u JOIN app.student_profiles p ON p.user_id = u.id "
              "WHERE u.active AND (coalesce(p.roll_number, '') = '' OR p.year IS NULL)",
    "department": "SELECT u.id, u.name FROM app.users u JOIN app.faculty_profiles p "
                  "ON p.user_id = u.id WHERE u.active AND trim(p.department) = ''"}


def read(admin_id):
    with db.transaction():
        # The same averages as on the Overview page, which hides those of small groups
        totals = institution.overview(admin_id)
        changes = institution.activity(admin_id)["entries"][:CHANGES]
        with db.get_connection(admin_id) as conn:
            def rows(sql):
                return conn.execute(sql).fetchall()

            missing = {kind: rows(f"{sql} ORDER BY lower(name), id") for kind, sql in MISSING.items()}
            people = rows("SELECT count(*) AS n FROM app.users WHERE active")[0]["n"]
            programmes = rows("SELECT count(*) AS n FROM app.programmes")[0]["n"]
            exams = rows("SELECT e.exam_date AS day, 'Exam: ' || e.name || ', ' || c.name AS title "
                         "FROM app.exams e JOIN app.courses c ON c.id = e.course_id "
                         "WHERE e.exam_date IS NOT NULL ORDER BY day, title")
    subjects = len(totals["courses"])
    return {"students": totals["students"], "faculty": totals["faculty"], "programmes": programmes,
            "subjects": subjects, "with_faculty": subjects - len(missing["faculty"]),
            "people": people, "can_sign_in": people - len(missing["sign_in"]),
            "exam_average": totals["totals"]["exams"], "support": totals["totals"]["support"],
            "missing": [{"kind": kind, "count": len(found), "first": found[:NAMES]}
                        for kind, found in missing.items() if found],
            "changes": changes, "exams": exams}
