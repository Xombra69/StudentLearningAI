"""The first page of faculty: what waits for them, over all the subjects they teach.

The database only shows them their own subjects."""
from app.database import db
from app.services.teaching import QUIZ_STATE, support

# A result counts as graded with marks or remarks, as in the list of an assignment
WORK = """
    SELECT a.id, a.course_id, a.title, a.due_at, count(*) AS handed_in,
           count(*) FILTER (WHERE s.marks IS NOT NULL OR s.feedback <> '') AS graded,
           count(*) FILTER (WHERE (s.marks IS NOT NULL OR s.feedback <> '') AND NOT s.published)
               AS hidden
    FROM app.assignments a JOIN app.assignment_submissions s ON s.assignment_id = a.id
    JOIN app.users u ON u.id = s.student_id AND u.active
    WHERE s.submitted_at IS NOT NULL GROUP BY a.id ORDER BY a.due_at, a.id"""


def read(faculty_id):
    with db.get_connection(faculty_id) as conn:
        def rows(sql, params=()):
            return conn.execute(sql, params).fetchall()

        profile = rows("SELECT department FROM app.faculty_profiles WHERE user_id = %s", (faculty_id,))
        courses = {c["id"]: c for c in rows("SELECT id, code, name FROM app.courses")}
        students = rows("SELECT count(DISTINCT e.student_id) AS n FROM app.enrolments e "
                        "JOIN app.users u ON u.id = e.student_id AND u.active")[0]["n"]
        work = rows(WORK)
        exams = rows("""
            SELECT e.id, e.course_id, e.name AS title, count(*) AS hidden
            FROM app.exams e JOIN app.exam_marks m ON m.exam_id = e.id AND NOT m.published
            GROUP BY e.id ORDER BY e.exam_date NULLS LAST, e.id""")
        quizzes = rows(f"""
            SELECT q.id, q.course_id, q.topic AS title, {QUIZ_STATE} AS state,
                   (SELECT count(*) FROM app.quiz_attempts a WHERE a.quiz_id = q.id) AS taken
            FROM app.quizzes q WHERE q.kind = 'class' ORDER BY q.created_at, q.id""")
        days = rows("SELECT a.day, array_agg(DISTINCT c.code ORDER BY c.code) AS courses "
                    "FROM app.attendance a JOIN app.courses c ON c.id = a.course_id "
                    "GROUP BY a.day ORDER BY a.day")
        events = rows("""
            SELECT day, title FROM (
                SELECT exam_date AS day, 'Exam: ' || name AS title FROM app.exams
                UNION ALL
                SELECT (due_at AT TIME ZONE interval '5 hours 30 minutes')::date,
                       'Assignment due: ' || title FROM app.assignments
                UNION ALL
                SELECT (closes_at AT TIME ZONE interval '5 hours 30 minutes')::date,
                       'Quiz closes: ' || topic FROM app.quizzes
                WHERE kind = 'class' AND status <> 'draft') e
            WHERE day IS NOT NULL ORDER BY day, title""")
        in_need = {s["id"] for s in support(conn) if s["reasons"]}

    def task(kind, item, count):
        return {"kind": kind, "id": getattr(item["id"], "hex", str(item["id"])), "title": item["title"],
                "course_id": item["course_id"], "course": courses[item["course_id"]]["name"],
                "count": count}

    tasks = ([task("grade", a, a["handed_in"] - a["graded"]) for a in work
              if a["handed_in"] > a["graded"]]
             + [task("publish_exam", e, e["hidden"]) for e in exams]
             + [task("publish_assignment", a, a["hidden"]) for a in work if a["hidden"]]
             + [task("release_quiz", q, q["taken"]) for q in quizzes
                if q["state"] == "closed" and q["taken"]]
             + [task("draft_quiz", q, 0) for q in quizzes if q["state"] == "draft"])
    return {"department": profile[0]["department"] if profile else "", "subjects": len(courses),
            "students": students, "handed_in": sum(a["handed_in"] for a in work),
            "graded": sum(a["graded"] for a in work), "quizzes": len(quizzes),
            "open_quizzes": sum(q["state"] == "open" for q in quizzes), "support": len(in_need),
            "tasks": tasks, "attendance": days, "events": events}
