"""What administrators see of the whole institution: totals, and who changed what.

A group of fewer than SMALLEST_GROUP students is never shown, because its total could reveal
one person's result. Departments and the institution add up only the courses that are shown.
Otherwise, a hidden course could be worked out from the difference."""
import re
from datetime import date

from app.database import db
from app.services import teaching

SMALLEST_GROUP = 5
KINDS = ("exams", "assignments", "quizzes")
NO_DEPARTMENT = "No department"
PAGE = 50


# ---- Totals ----

def _average(parts):
    """The average of all results together. Each part is (number of results, sum of percents)."""
    results = sum(n for n, _ in parts)
    return round(float(sum(total for _, total in parts) / results), 1) if results else None


def _summary(courses):
    """Averages, and how many people are on a support list, over the courses that are shown."""
    listed = [c["listed"] for c in courses if c["listed"] is not None]
    return {**{kind: _average([c[kind] for c in courses if c[kind]]) for kind in KINDS},
            "support": len(set().union(*listed)) if listed else None}


def overview(admin_id):
    with db.get_connection(admin_id) as conn:
        def rows(sql):
            return conn.execute(sql).fetchall()

        people = {r["role"]: r["n"] for r in rows(
            "SELECT role, count(*) AS n FROM app.users WHERE active GROUP BY role")}
        courses = {r["id"]: {**r, "members": set(), "departments": {}, "listed": None,
                             **dict.fromkeys(KINDS)}
                   for r in rows("SELECT id, code, name, term FROM app.courses "
                                 "ORDER BY term DESC, lower(code), id")}
        for r in rows("SELECT course_id, student_id FROM app.enrolments"):
            courses[r["course_id"]]["members"].add(r["student_id"])
        # Courses have no department of their own: they belong to those of their faculty
        for r in rows("SELECT f.course_id, trim(p.department) AS name FROM app.course_faculty f "
                      "JOIN app.faculty_profiles p ON p.user_id = f.faculty_id "
                      "WHERE trim(p.department) <> '' ORDER BY p.department"):
            courses[r["course_id"]]["departments"].setdefault(r["name"].casefold(), r["name"])
        for r in rows(f"""
                SELECT course_id, kind, count(DISTINCT student_id) AS students,
                       count(*) AS results, sum(percent) AS percents
                FROM ({teaching.RESULTS}) r WHERE percent IS NOT NULL GROUP BY course_id, kind
                UNION ALL
                SELECT course_id, 'quizzes', students, results, percents
                FROM app.class_quiz_totals()"""):
            if r["students"] >= SMALLEST_GROUP:
                courses[r["course_id"]][r["kind"]] = (r["results"], r["percents"])
        checked = {}
        for r in teaching.support(conn):
            checked.setdefault(r["course_id"], []).append(r)
        for course_id, students in checked.items():
            if len(students) >= SMALLEST_GROUP:
                courses[course_id]["listed"] = {s["id"] for s in students if s["reasons"]}
        study = rows("SELECT students, minutes, quizzes FROM app.study_totals()")[0]

    departments = {}
    for course in courses.values():
        for key, name in (course["departments"] or {"": NO_DEPARTMENT}).items():
            departments.setdefault(key, (name, []))[1].append(course)
    return {
        "smallest_group": SMALLEST_GROUP,
        "students": people.get("student", 0), "faculty": people.get("faculty", 0),
        "totals": _summary(courses.values()),
        "study": study if study["students"] is not None else None,
        "departments": [
            {"name": name, "courses": len(group),
             "students": len(set().union(*(c["members"] for c in group))), **_summary(group)}
            for _, (name, group) in sorted(departments.items(), key=lambda d: (d[0] == "", d[0]))],
        "courses": [{**{k: c[k] for k in ("id", "code", "name", "term")},
                     "students": len(c["members"]), **_summary([c])} for c in courses.values()]}


# ---- Activity log ----

MARKS = "l.record IN ('exam_marks', 'assignment_submissions')"
FILTERS = {
    "all": "true",
    "marks": MARKS,
    # Someone already had a result, and it was changed or removed
    "corrections": f"""{MARKS} AND l.action <> 'insert'
        AND (l.old_values ->> 'marks' IS NOT NULL OR l.old_values ->> 'absent' = 'true')
        AND (l.old_values -> 'marks', l.old_values -> 'absent')
            IS DISTINCT FROM (l.new_values -> 'marks', l.new_values -> 'absent')""",
    "exams": "l.record = 'exams'",
    "accounts": "l.record = 'users'"}
ROLES = {"student": "student", "faculty": "faculty", "admin": "administrator"}


PERSON = "CASE WHEN l.record = 'users' THEN l.record_id ELSE (v.now ->> 'student_id')::bigint END"
MOST_WORDS = 8
# One word of a search. It finds the people, courses and work with that name first, because looking
# up the names of every line would take seconds. Accounts and exams are also found by an old name
MENTIONS = f"""(
    l.actor_id IN (SELECT id FROM app.users WHERE name ILIKE %(word)s)
    OR {PERSON} IN (SELECT id FROM app.users WHERE name ILIKE %(word)s)
    OR {PERSON} IN (SELECT user_id FROM app.student_profiles WHERE roll_number ILIKE %(word)s)
    OR (v.now ->> 'course_id')::bigint IN (SELECT id FROM app.courses WHERE code ILIKE %(word)s)
    OR (v.now ->> 'exam_id')::bigint IN (SELECT id FROM app.exams WHERE name ILIKE %(word)s)
    OR (v.now ->> 'assignment_id')::bigint IN
        (SELECT id FROM app.assignments WHERE title ILIKE %(word)s)
    OR (l.record IN ('users', 'exams') AND v.now ->> 'name' ILIKE %(word)s))"""


def activity(admin_id, show="all", search="", before=None):
    """The newest changes first. before is the ID of the last one already on the page."""
    words = {f"word{n}": "%" + re.sub(r"([\\%_])", r"\\\1", word) + "%"
             for n, word in enumerate(search.split()[:MOST_WORDS])}
    mentioned = "".join(" AND " + MENTIONS.replace("%(word)s", f"%({name})s") for name in words)
    with db.get_connection(admin_id) as conn:
        found = conn.execute(f"""
            WITH lines AS MATERIALIZED (
                SELECT l.*, v.now, {PERSON} AS person_id FROM app.audit_logs l
                CROSS JOIN LATERAL (SELECT coalesce(l.new_values, l.old_values) AS now) v
                WHERE ({FILTERS[show]}) AND (%(before)s::bigint IS NULL OR l.id < %(before)s)
                    -- A new account is connected to its sign-in at once. That is one event
                    AND NOT (l.record = 'users' AND l.action = 'update'
                             AND l.old_values ->> 'firebase_uid' IS NULL
                             AND l.old_values - 'firebase_uid' = l.new_values - 'firebase_uid')
                    {mentioned}
                ORDER BY l.id DESC LIMIT %(limit)s)
            SELECT l.id, l.created_at, l.record, l.action, l.old_values, l.new_values,
                   a.name AS actor, p.name AS person, s.roll_number, c.code AS course,
                   CASE WHEN l.record = 'exams' THEN l.now ->> 'name'
                        ELSE coalesce(e.name, t.title) END AS item
            FROM lines l
            LEFT JOIN app.users a ON a.id = l.actor_id
            LEFT JOIN app.users p ON p.id = l.person_id
            LEFT JOIN app.student_profiles s ON s.user_id = l.person_id
            LEFT JOIN app.courses c ON c.id = (l.now ->> 'course_id')::bigint
            LEFT JOIN app.exams e ON e.id = (l.now ->> 'exam_id')::bigint
            LEFT JOIN app.assignments t ON t.id = (l.now ->> 'assignment_id')::bigint
            ORDER BY l.id DESC""", {**words, "before": before, "limit": PAGE + 1}).fetchall()
    return {"more": len(found) > PAGE, "entries": [_entry(db.plain(r)) for r in found[:PAGE]]}


def _entry(row):
    old, new = row["old_values"] or {}, row["new_values"] or {}
    person = row["person"] and " ".join(
        filter(None, [row["person"], row["roll_number"] and f"({row['roll_number']})"]))
    return {"id": row["id"], "created_at": row["created_at"], "actor": row["actor"],
            "about": " · ".join(filter(None, [person, row["item"], row["course"]])),
            "changes": DESCRIBE[row["record"]](row["action"], old, new) or ["Details changed"]}


def _shown(value):
    if value is None or value == "":
        return "nothing"
    return f"{value:g}" if isinstance(value, float | int) else str(value)


def _different(old, new, names):
    return [f"{label} changed: {_shown(old[name])} → {_shown(new[name])}"
            for name, label in names.items() if old[name] != new[name]]


def _published(old, new):
    if old["published"] == new["published"]:
        return []
    return ["Shown to the student" if new["published"] else "Hidden from the student"]


def _result(values):
    return "absent" if values["absent"] else _shown(values["marks"])


def _exam_mark(action, old, new):
    if action == "insert":
        return [f"Marks entered: {_result(new)}"]
    if action == "delete":
        return [f"Marks removed: {_result(old)}"]
    changed = [f"Marks changed: {_result(old)} → {_result(new)}"] if _result(old) != _result(new) else []
    return changed + _published(old, new)


def _hand_in(action, old, new):
    def state(values):
        return "Handed in" if values["submitted_at"] else "Not handed in"

    if action != "update":
        values = new or old
        marks = "" if values["marks"] is None else f", marks {_shown(values['marks'])}"
        return [("Recorded: " if new else "Record removed: ") + state(values).lower() + marks]
    changed = [state(new)] if state(old) != state(new) else []
    changed += _different(old, new, {"marks": "Marks"})
    if old["feedback"] != new["feedback"]:
        changed.append("Feedback changed")      # the text itself stays between them
    return changed + _published(old, new)


def _attendance(action, old, new):
    def state(values):
        return "present" if values["present"] else "absent"

    day = date.fromisoformat((new or old)["day"])
    about = f"Attendance of {day.day} {day:%b %Y}"
    if action == "delete":
        return [f"{about} removed: {state(old)}"]
    return [f"{about} changed: {state(old)} → {state(new)}"]


def _exam(action, old, new):
    if action == "update":
        return _different(old, new, {"name": "Name", "type": "Type", "exam_date": "Date",
                                     "max_marks": "Maximum marks"})
    values = new or old
    return [f"Exam {'added' if new else 'deleted'}, maximum marks {_shown(values['max_marks'])}"]


def _account(action, old, new):
    if action == "insert":
        return [f"Account added: {ROLES[new['role']]}"]
    if action == "delete":
        return ["Account deleted"]
    changed = _different(old, new, {"name": "Name", "email": "Email"})
    if old["role"] != new["role"]:
        changed.append(f"Role changed: {ROLES[old['role']]} → {ROLES[new['role']]}")
    if old["active"] != new["active"]:
        changed.append(f"Account switched {'on' if new['active'] else 'off'}")
    if new.get("erased_at") and not old.get("erased_at"):
        changed.append("Private study data deleted, 90 days after leaving")
    if old["firebase_uid"] != new["firebase_uid"]:
        changed.append("Connected to another sign-in account")
    return changed


DESCRIBE = {"exam_marks": _exam_mark, "assignment_submissions": _hand_in, "exams": _exam,
            "users": _account, "attendance": _attendance}
