"""Marks and assignments. Faculty enter them, and students see what was published.

The database makes sure that faculty only reach the courses they teach, and that students
only see their own published results."""
import json
from contextlib import nullcontext

from psycopg.errors import CheckViolation, ForeignKeyViolation

from app import storage
from app.agents import performance_agent
from app.core.errors import NotFound, RuleError
from app.database import db
from app.services import hand_ins as hand_ins_files
from app.utils import clock

# The support list. Fixed rules, not AI, so that faculty can see exactly why someone is on it
LOW_AVERAGE = 40        # percent
MOST_ABSENCES = 2
MOST_MISSED = 2

NOT_ENROLLED = "Someone in this list no longer takes this subject. Open the page again."
RESULTS = """
    SELECT m.course_id, m.student_id, 'exams' AS kind, 100 * m.marks / e.max_marks AS percent,
           m.absent, false AS missed
    FROM app.exam_marks m JOIN app.exams e ON e.id = m.exam_id
    UNION ALL
    SELECT s.course_id, s.student_id, 'assignments', 100 * s.marks / a.max_marks, false,
           s.submitted_at IS NULL AND a.due_at < now()
    FROM app.assignment_submissions s JOIN app.assignments a ON a.id = s.assignment_id"""


# The files a student handed in for an assignment, with what faculty marked on them. The database
# shows a student these marks only after the result was published
FILES = """coalesce((
    SELECT jsonb_agg(jsonb_build_object('id', f.id, 'name', f.name, 'kind', f.kind, 'size', f.size,
                                        'annotations', coalesce(n.items, '[]')) ORDER BY f.position)
    FROM app.submission_files f LEFT JOIN app.file_annotations n ON n.file_id = f.id WHERE f.assignment_id = s.assignment_id
        AND f.student_id = s.student_id), '[]') AS files"""
# The questions of an assignment that faculty attached
QUESTIONS = """coalesce((
    SELECT jsonb_agg(jsonb_build_object('id', f.id, 'name', f.name, 'kind', f.kind, 'size', f.size)
                     ORDER BY f.position)
    FROM app.assignment_files f WHERE f.assignment_id = a.id), '[]') AS question_files"""
MOST_QUESTIONS = 10     # files of one assignment
HAS_FILES = "This student handed in files, so their work stays recorded as handed in."

# How far a class quiz is. A quiz that is open can still close by itself at closes_at
QUIZ_STATE = """CASE WHEN q.status = 'draft' THEN 'draft' WHEN q.results_released THEN 'released'
    WHEN q.status = 'closed' OR q.closes_at <= now() THEN 'closed'
    WHEN q.opens_at > now() THEN 'scheduled' ELSE 'open' END"""


def _rows(conn, sql, params=()):
    return [db.plain(row) for row in conn.execute(sql, params)]


def _one(conn, what, sql, params):
    row = db.plain(conn.execute(sql, params).fetchone())
    if row is None:
        raise NotFound(what)
    return row


# ---- Courses of a faculty member ----

def courses(faculty_id):
    with db.get_connection(faculty_id) as conn:
        return _rows(conn, "SELECT id, code, name, term FROM app.courses "
                           "ORDER BY term DESC, lower(code), id")


def course(faculty_id, course_id):
    with db.get_connection(faculty_id) as conn:
        found = _one(conn, "Subject", "SELECT id, code, name, term FROM app.courses WHERE id = %s",
                     (course_id,))
        students = conn.execute("SELECT count(*) AS n FROM app.enrolments WHERE course_id = %s",
                                (course_id,)).fetchone()["n"]
        exams = _rows(conn, """
            SELECT e.id, e.name, e.type, e.exam_date, e.max_marks, count(m.id) AS recorded,
                   count(m.id) FILTER (WHERE m.published) AS published
            FROM app.exams e LEFT JOIN app.exam_marks m ON m.exam_id = e.id
            WHERE e.course_id = %s GROUP BY e.id ORDER BY e.exam_date NULLS LAST, e.id""",
                      (course_id,))
        assignments = _rows(conn, f"""
            SELECT a.id, a.title, a.instructions, a.due_at, a.max_marks, {QUESTIONS},
                   count(s.id) AS recorded,
                   count(s.id) FILTER (WHERE s.published) AS published
            FROM app.assignments a LEFT JOIN app.assignment_submissions s ON s.assignment_id = a.id
            WHERE a.course_id = %s GROUP BY a.id ORDER BY a.due_at DESC, a.id""", (course_id,))
        quizzes = _rows(conn, f"""
            SELECT q.id, q.topic, q.opens_at, q.closes_at, {QUIZ_STATE} AS state,
                   (SELECT count(*) FROM app.quiz_questions x WHERE x.quiz_id = q.id) AS questions,
                   (SELECT count(*) FROM app.quiz_attempts a WHERE a.quiz_id = q.id) AS handed_in
            FROM app.quizzes q WHERE q.course_id = %s ORDER BY q.created_at DESC, q.id""",
                        (course_id,))
        return {**found, "students": students, "exams": exams, "assignments": assignments,
                "quizzes": [{**q, "id": q["id"].hex} for q in quizzes],
                "support": [s for s in support(conn, course_id) if s["reasons"]]}


def support(conn, course_id=None):
    """Everyone with results in the course, or in every course the asker may see. Those who may
    need support have reasons."""
    found = conn.execute(f"""
        SELECT r.course_id, u.id, u.name, p.roll_number, avg(r.percent) AS average,
               count(*) FILTER (WHERE r.absent) AS absences,
               count(*) FILTER (WHERE r.missed) AS missed
        FROM ({RESULTS}) r JOIN app.users u ON u.id = r.student_id AND u.active
        LEFT JOIN app.student_profiles p ON p.user_id = u.id
        WHERE %(id)s::bigint IS NULL OR r.course_id = %(id)s
        GROUP BY r.course_id, u.id, p.roll_number ORDER BY average NULLS LAST, lower(u.name)""",
                        {"id": course_id}).fetchall()
    checked = []
    for row in found:
        reasons = []
        if row["average"] is not None and row["average"] < LOW_AVERAGE:
            # One decimal, so that 39.6 does not look like the 40 it is below
            shown = min(round(float(row["average"]), 1), LOW_AVERAGE - 0.1)
            reasons.append(f"Average {shown:g}%, below {LOW_AVERAGE}%")
        if row["absences"] >= MOST_ABSENCES:
            reasons.append(f"Absent from {row['absences']} exams")
        if row["missed"] >= MOST_MISSED:
            reasons.append(f"Did not hand in {row['missed']} assignments")
        checked.append({"course_id": row["course_id"], "id": row["id"], "name": row["name"],
                        "roll_number": row["roll_number"], "reasons": reasons})
    return checked


# ---- Practice that students chose to share ----

def shared_practice(faculty_id, course_id):
    with db.get_connection(faculty_id) as conn:
        _one(conn, "Subject", "SELECT id FROM app.courses WHERE id = %s", (course_id,))
        students = _rows(conn, """
            SELECT u.id, u.name, p.roll_number, s.minutes, s.days, s.missed, s.quizzes
            FROM app.shared_study(%s) s JOIN app.users u ON u.id = s.student_id
            LEFT JOIN app.student_profiles p ON p.user_id = u.id
            ORDER BY p.roll_number NULLS LAST, lower(u.name), u.id""", (course_id,))
        topics = {}
        for row in conn.execute("SELECT * FROM app.shared_topics(%s)", (course_id,)):
            percent = round(100 * row["correct"] / row["total"])
            topics.setdefault(row["student_id"], []).append(
                {"topic": row["topic"], "percent": percent, "quizzes": row["quizzes"],
                 "level": performance_agent.level(percent)})
    return [{**s, "topics": sorted(topics.get(s["id"], []),
                                   key=lambda t: (t["percent"], t["topic"].casefold()))}
            for s in students]


# ---- Exam marks ----

def _exam(conn, exam_id):
    return _one(conn, "Exam", "SELECT id, course_id, name, type, exam_date, max_marks "
                              "FROM app.exams WHERE id = %s", (exam_id,))


def _exam_register(conn, exam_id):
    exam = _exam(conn, exam_id)
    students = _rows(conn, """
        SELECT u.id, u.name, p.roll_number, m.marks, coalesce(m.absent, false) AS absent,
               coalesce(m.published, false) AS published
        FROM app.enrolments e JOIN app.users u ON u.id = e.student_id
        LEFT JOIN app.student_profiles p ON p.user_id = u.id
        LEFT JOIN app.exam_marks m ON m.student_id = u.id AND m.exam_id = %s
        WHERE e.course_id = %s AND (u.active OR m.id IS NOT NULL)
        ORDER BY p.roll_number NULLS LAST, lower(u.name), u.id""", (exam_id, exam["course_id"]))
    return {**exam, "students": students}


def exam_register(faculty_id, exam_id):
    with db.get_connection(faculty_id) as conn:
        return _exam_register(conn, exam_id)


def save_marks(faculty_id, exam_id, entries):
    """Each entry has marks, or absent, or neither to clear it. New ones are not published yet."""
    try:
        with db.get_connection(faculty_id) as conn:
            exam = _exam(conn, exam_id)
            for entry in entries:
                student = entry["student_id"]
                if entry["marks"] is None and not entry["absent"]:
                    conn.execute("DELETE FROM app.exam_marks WHERE exam_id = %s AND student_id = %s",
                                 (exam_id, student))
                    continue
                conn.execute(
                    "INSERT INTO app.exam_marks (institution_id, exam_id, course_id, student_id, "
                    "marks, absent, entered_by) VALUES (app.my_institution(), %s, %s, %s, %s, %s, %s) "
                    "ON CONFLICT (exam_id, student_id) DO UPDATE SET marks = excluded.marks, "
                    "absent = excluded.absent",
                    (exam_id, exam["course_id"], student, entry["marks"], entry["absent"], faculty_id))
            return _exam_register(conn, exam_id)
    except CheckViolation:
        raise RuleError(f"The highest mark is {exam['max_marks']:g}. Nothing was saved.") from None
    except ForeignKeyViolation:
        raise RuleError(NOT_ENROLLED) from None


def publish_marks(faculty_id, exam_id, published):
    with db.get_connection(faculty_id) as conn:
        _exam(conn, exam_id)
        conn.execute("UPDATE app.exam_marks SET published = %s WHERE exam_id = %s "
                     "AND published <> %s", (published, exam_id, published))
        return _exam_register(conn, exam_id)


# ---- Assignments ----

def _assignment(conn, assignment_id):
    return _one(conn, "Assignment", "SELECT id, course_id, title, instructions, due_at, max_marks "
                                    "FROM app.assignments WHERE id = %s", (assignment_id,))


def add_assignment(faculty_id, course_id, title, due_at, instructions="", max_marks=None, files=()):
    """files are the questions, as (name, data) pairs."""
    with db.get_connection(faculty_id) as conn:
        _one(conn, "Subject", "SELECT id FROM app.courses WHERE id = %s", (course_id,))
    # All or nothing, because students are told about the assignment at once
    with (hand_ins_files.stored(faculty_id, files) if files else nullcontext([]) as records,
          db.get_connection(faculty_id) as conn):
        made = conn.execute("INSERT INTO app.assignments (institution_id, course_id, created_by, title, "
                     "instructions, due_at, max_marks) "
                     "VALUES (app.my_institution(), %s, %s, %s, %s, %s, %s) RETURNING id",
                     (course_id, faculty_id, title, instructions, db.from_india(due_at.isoformat()),
                      max_marks)).fetchone()["id"]
        _attach(conn, made, course_id, records)
    return course(faculty_id, course_id)


def change_assignment(faculty_id, assignment_id, title, due_at, instructions="", max_marks=None):
    try:
        with db.get_connection(faculty_id) as conn:
            course_id = _assignment(conn, assignment_id)["course_id"]
            conn.execute("UPDATE app.assignments SET title = %s, instructions = %s, due_at = %s, "
                         "max_marks = %s WHERE id = %s",
                         (title, instructions, db.from_india(due_at.isoformat()), max_marks,
                          assignment_id))
    except CheckViolation:
        raise RuleError("Some students already have marks that do not fit this maximum.") from None
    return course(faculty_id, course_id)


def extend_deadline(faculty_id, assignment_id, due_at):
    """Students who are not graded yet are notified, and can hand in again."""
    later = db.from_india(due_at.isoformat())
    with db.get_connection(faculty_id) as conn:
        found = conn.execute("SELECT course_id, %s::timestamptz > greatest(due_at, now()) AS later "
                             "FROM app.assignments WHERE id = %s FOR UPDATE",
                             (later, assignment_id)).fetchone()
        if found is None:
            raise NotFound("Assignment")
        if not found["later"]:
            raise RuleError("Choose a time that is later than now and than the old deadline.")
        conn.execute("UPDATE app.assignments SET due_at = %s WHERE id = %s", (later, assignment_id))
    return course(faculty_id, found["course_id"])


def _attach(conn, assignment_id, course_id, records):
    for file in records:
        conn.execute("INSERT INTO app.assignment_files (institution_id, assignment_id, course_id, "
                     "name, kind, size, storage_path) "
                     "VALUES (app.my_institution(), %s, %s, %s, %s, %s, %s)",
                     (assignment_id, course_id, file["name"], file["kind"], file["size"], file["path"]))


def add_question_files(faculty_id, assignment_id, files):
    with db.get_connection(faculty_id) as conn:
        course_id = _assignment(conn, assignment_id)["course_id"]
    with hand_ins_files.stored(faculty_id, files) as records, db.get_connection(faculty_id) as conn:
        # Locked, so that two uploads at once cannot both pass the limit
        conn.execute("SELECT 1 FROM app.assignments WHERE id = %s FOR UPDATE", (assignment_id,))
        _attach(conn, assignment_id, course_id, records)
        if conn.execute("SELECT count(*) AS n FROM app.assignment_files WHERE assignment_id = %s",
                        (assignment_id,)).fetchone()["n"] > MOST_QUESTIONS:
            raise RuleError(f"An assignment can have up to {MOST_QUESTIONS} question files.")
    return course(faculty_id, course_id)


def delete_question_file(faculty_id, file_id):
    with db.get_connection(faculty_id) as conn:
        gone = _one(conn, "File", "DELETE FROM app.assignment_files WHERE id = %s "
                                  "RETURNING course_id, storage_path", (db.as_uuid(file_id),))
    storage.discard(gone["storage_path"])
    return course(faculty_id, gone["course_id"])


def delete_assignment(faculty_id, assignment_id):
    try:
        with db.get_connection(faculty_id) as conn:
            course_id = _assignment(conn, assignment_id)["course_id"]
            paths = [r["storage_path"] for r in conn.execute(
                "SELECT storage_path FROM app.assignment_files WHERE assignment_id = %s",
                (assignment_id,))]
            conn.execute("DELETE FROM app.assignments WHERE id = %s", (assignment_id,))
    except ForeignKeyViolation:
        raise RuleError("Hand-ins were already recorded for this assignment, so it stays.") from None
    for path in paths:
        storage.discard(path)
    return course(faculty_id, course_id)


def _hand_ins(conn, assignment_id):
    assignment = _assignment(conn, assignment_id)
    students = _rows(conn, f"""
        SELECT u.id, u.name, p.roll_number, s.marks, coalesce(s.feedback, '') AS feedback,
               CASE WHEN s.id IS NOT NULL THEN s.submitted_at IS NOT NULL END AS handed_in,
               coalesce(s.published, false) AS published, s.submitted_at AS handed_in_at, {FILES}
        FROM app.enrolments e JOIN app.users u ON u.id = e.student_id
        LEFT JOIN app.student_profiles p ON p.user_id = u.id
        LEFT JOIN app.assignment_submissions s ON s.student_id = u.id AND s.assignment_id = %s
        WHERE e.course_id = %s AND (u.active OR s.id IS NOT NULL)
        ORDER BY p.roll_number NULLS LAST, lower(u.name), u.id""",
                     (assignment_id, assignment["course_id"]))
    return {**assignment, "students": students}


def hand_ins(faculty_id, assignment_id):
    with db.get_connection(faculty_id) as conn:
        return _hand_ins(conn, assignment_id)


def save_hand_ins(faculty_id, assignment_id, entries):
    """handed_in is yes, no, or empty to clear the record."""
    try:
        with db.get_connection(faculty_id) as conn:
            assignment = _assignment(conn, assignment_id)
            highest = assignment["max_marks"]
            for entry in entries:
                student, marks = entry["student_id"], entry["marks"]
                if marks is not None and not entry["handed_in"]:
                    raise RuleError("Only work that was handed in can have marks.")
                if marks is not None and highest is None:
                    raise RuleError("This assignment has no maximum marks. Set them first.")
                if not entry["handed_in"] and conn.execute(
                        "SELECT 1 FROM app.submission_files WHERE assignment_id = %s AND student_id = %s",
                        (assignment_id, student)).fetchone():
                    raise RuleError(HAS_FILES)
                if entry["handed_in"] is None:
                    conn.execute("DELETE FROM app.assignment_submissions "
                                 "WHERE assignment_id = %s AND student_id = %s",
                                 (assignment_id, student))
                    continue
                conn.execute(
                    "INSERT INTO app.assignment_submissions AS old (institution_id, assignment_id, "
                    "course_id, student_id, submitted_at, marks, feedback) VALUES "
                    "(app.my_institution(), %s, %s, %s, CASE WHEN %s THEN now() END, %s, %s) "
                    "ON CONFLICT (assignment_id, student_id) DO UPDATE SET marks = excluded.marks, "
                    "feedback = excluded.feedback, submitted_at = CASE WHEN excluded.submitted_at "
                    "IS NOT NULL THEN coalesce(old.submitted_at, excluded.submitted_at) END",
                    (assignment_id, assignment["course_id"], student, entry["handed_in"], marks,
                     entry["feedback"]))
            return _hand_ins(conn, assignment_id)
    except CheckViolation:
        raise RuleError(f"The highest mark is {highest:g}. Nothing was saved.") from None
    except ForeignKeyViolation:
        raise RuleError(NOT_ENROLLED) from None


def grade(faculty_id, assignment_id, student_id, entry, files, published):
    """The marks and remarks of one student, what was marked on their files, and whether they see
    it now. files has the ID and annotations of every file that was looked at."""
    with db.transaction():
        save_hand_ins(faculty_id, assignment_id, [{"student_id": student_id, **entry}])
        with db.get_connection(faculty_id) as conn:
            there = {r["id"] for r in conn.execute(
                "SELECT id FROM app.submission_files WHERE assignment_id = %s AND student_id = %s",
                (assignment_id, student_id))}
            if {db.as_uuid(file["id"]) for file in files} != there:
                raise RuleError("The student has handed in other files meanwhile. Open their work again.")
            for file in files:
                conn.execute(
                    "INSERT INTO app.file_annotations (file_id, institution_id, items) "
                    "VALUES (%s, app.my_institution(), %s) "
                    "ON CONFLICT (file_id) DO UPDATE SET items = excluded.items",
                    (db.as_uuid(file["id"]), json.dumps(file["annotations"])))
            conn.execute("UPDATE app.assignment_submissions SET published = %s WHERE assignment_id = %s "
                         "AND student_id = %s AND published <> %s",
                         (published, assignment_id, student_id, published))
            return _hand_ins(conn, assignment_id)


def publish_hand_ins(faculty_id, assignment_id, published):
    with db.get_connection(faculty_id) as conn:
        _assignment(conn, assignment_id)
        conn.execute("UPDATE app.assignment_submissions SET published = %s WHERE assignment_id = %s "
                     "AND published <> %s", (published, assignment_id, published))
        return _hand_ins(conn, assignment_id)


# ---- Attendance ----

def _attendance(conn, course_id, day):
    _one(conn, "Subject", "SELECT id FROM app.courses WHERE id = %s", (course_id,))
    days = [row["day"] for row in _rows(
        conn, "SELECT DISTINCT day FROM app.attendance WHERE course_id = %s ORDER BY day DESC",
        (course_id,))]
    students = _rows(conn, """
        SELECT u.id, u.name, p.roll_number, a.present, coalesce(t.attended, 0) AS attended,
               coalesce(t.held, 0) AS held
        FROM app.enrolments e JOIN app.users u ON u.id = e.student_id
        LEFT JOIN app.student_profiles p ON p.user_id = u.id
        LEFT JOIN app.attendance a ON a.course_id = e.course_id AND a.student_id = u.id
            AND a.day = %(day)s
        LEFT JOIN (SELECT student_id, count(*) AS held, count(*) FILTER (WHERE present) AS attended
                   FROM app.attendance WHERE course_id = %(course)s GROUP BY student_id) t
            ON t.student_id = u.id
        WHERE e.course_id = %(course)s AND (u.active OR a.id IS NOT NULL)
        ORDER BY p.roll_number NULLS LAST, lower(u.name), u.id""", {"day": day, "course": course_id})
    return {"day": day, "saved": str(day) in map(str, days), "days": days, "students": students}


def attendance(faculty_id, course_id, day):
    with db.get_connection(faculty_id) as conn:
        return _attendance(conn, course_id, day)


def save_attendance(faculty_id, course_id, day, entries):
    """present is yes, no, or empty to clear the record. Students see it at once."""
    if day > clock.today():
        raise RuleError("This day is still to come. Choose today or an earlier day.")
    try:
        with db.get_connection(faculty_id) as conn:
            _one(conn, "Subject", "SELECT id FROM app.courses WHERE id = %s", (course_id,))
            for entry in entries:
                if entry["present"] is None:
                    conn.execute("DELETE FROM app.attendance WHERE course_id = %s AND day = %s "
                                 "AND student_id = %s", (course_id, day, entry["student_id"]))
                    continue
                conn.execute(
                    "INSERT INTO app.attendance (institution_id, course_id, student_id, day, present, "
                    "entered_by) VALUES (app.my_institution(), %s, %s, %s, %s, %s) "
                    "ON CONFLICT (course_id, day, student_id) DO UPDATE SET present = excluded.present",
                    (course_id, entry["student_id"], day, entry["present"], faculty_id))
            return _attendance(conn, course_id, day)
    except ForeignKeyViolation:
        raise RuleError(NOT_ENROLLED) from None


def delete_attendance(faculty_id, course_id, day):
    """For a day without a class that was saved by mistake."""
    with db.get_connection(faculty_id) as conn:
        _one(conn, "Subject", "SELECT id FROM app.courses WHERE id = %s", (course_id,))
        conn.execute("DELETE FROM app.attendance WHERE course_id = %s AND day = %s",
                     (course_id, day))
        return _attendance(conn, course_id, day)


# ---- What a student sees ----

def my_courses(student_id):
    """The student's courses with their own published results. Unpublished ones stay hidden."""
    with db.get_connection(student_id) as conn:
        found = _rows(conn, "SELECT id, code, name, term FROM app.courses "
                            "ORDER BY term DESC, lower(code), id")
        exams = _rows(conn, """
            SELECT e.course_id, e.id, e.name, e.type, e.exam_date, e.max_marks, m.marks,
                   coalesce(m.absent, false) AS absent, m.id IS NOT NULL AS published
            FROM app.exams e LEFT JOIN app.exam_marks m ON m.exam_id = e.id AND m.student_id = %s
            ORDER BY e.exam_date NULLS LAST, e.id""", (student_id,))
        assignments = _rows(conn, f"""
            SELECT a.course_id, a.id, a.title, a.instructions, a.due_at, a.max_marks, s.marks,
                   {QUESTIONS},
                   a.due_at < now() AS past, coalesce(s.feedback, '') AS feedback,
                   CASE WHEN s.id IS NOT NULL THEN s.submitted_at IS NOT NULL END AS handed_in,
                   s.id IS NOT NULL AS published,
                   (SELECT min(f.created_at) FROM app.submission_files f
                    WHERE f.assignment_id = a.id AND f.student_id = %s) AS handed_in_at,
                   {FILES.replace("s.assignment_id", "a.id").replace("s.student_id", "app.me()")}
            FROM app.assignments a
            LEFT JOIN app.assignment_submissions s ON s.assignment_id = a.id AND s.student_id = %s
            ORDER BY a.due_at DESC, a.id""", (student_id, student_id))
        quizzes = _rows(conn, f"""
            SELECT q.course_id, q.id, q.topic, q.opens_at, q.closes_at, {QUIZ_STATE} AS state,
                   app.handed_in_at(q.id) AS handed_in_at, a.score, a.total
            FROM app.quizzes q
            LEFT JOIN app.quiz_attempts a ON a.quiz_id = q.id AND a.student_id = %s
            WHERE q.kind = 'class' ORDER BY q.created_at DESC, q.id""", (student_id,))
        attended = {row["course_id"]: {"attended": row["attended"], "held": row["held"]}
                    for row in conn.execute("""
            SELECT course_id, count(*) AS held, count(*) FILTER (WHERE present) AS attended
            FROM app.attendance WHERE student_id = %s GROUP BY course_id""", (student_id,))}
    return [{**c, "exams": [e for e in exams if e["course_id"] == c["id"]],
             "assignments": [a for a in assignments if a["course_id"] == c["id"]],
             "quizzes": [{**q, "id": q["id"].hex} for q in quizzes if q["course_id"] == c["id"]],
             "attendance": attended.get(c["id"], {"attended": 0, "held": 0})}
            for c in found]
