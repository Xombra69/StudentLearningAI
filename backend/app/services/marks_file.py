"""The marks and attendance of a subject as an Excel file, for the records of the college."""
import io

import xlsxwriter

from app.core.errors import NotFound
from app.database import db


def make(faculty_id, course_id):
    """Everything that was entered, also what students cannot see yet."""
    with db.get_connection(faculty_id) as conn:
        def rows(sql):
            return conn.execute(sql, {"course": course_id}).fetchall()

        if not rows("SELECT 1 FROM app.courses WHERE id = %(course)s"):
            raise NotFound("Subject")
        exams = rows("SELECT id, name AS title, exam_date AS day, max_marks FROM app.exams "
                     "WHERE course_id = %(course)s ORDER BY exam_date NULLS LAST, id")
        assignments = rows("SELECT id, title, (due_at AT TIME ZONE interval '5 hours 30 minutes')::date "
                           "AS day, max_marks FROM app.assignments WHERE course_id = %(course)s "
                           "ORDER BY due_at, id")
        marks = {(r["exam_id"], r["student_id"]): "Absent" if r["absent"] else float(r["marks"])
                 for r in rows("SELECT exam_id, student_id, marks, absent FROM app.exam_marks "
                               "WHERE course_id = %(course)s")}
        work = {(r["assignment_id"], r["student_id"]): _work(r)
                for r in rows("SELECT assignment_id, student_id, marks, submitted_at "
                              "FROM app.assignment_submissions WHERE course_id = %(course)s")}
        present = {(r["day"], r["student_id"]): r["present"]
                   for r in rows("SELECT day, student_id, present FROM app.attendance "
                                 "WHERE course_id = %(course)s")}
        students = rows("""
            SELECT u.id, u.name, p.roll_number, u.active
            FROM app.enrolments e JOIN app.users u ON u.id = e.student_id
            LEFT JOIN app.student_profiles p ON p.user_id = u.id
            WHERE e.course_id = %(course)s
            ORDER BY p.roll_number NULLS LAST, lower(u.name), u.id""")

    # Someone who left is only listed with what was recorded about them
    recorded = {student for _, student in (*marks, *work, *present)}
    students = [s for s in students if s["active"] or s["id"] in recorded]
    who = [[s["roll_number"], s["name"]] for s in students]
    days = sorted({day for day, _ in present})

    first = [_heading(e) for e in exams] + [_heading(a) for a in assignments]
    results = [[marks.get((e["id"], s["id"])) for e in exams]
               + [work.get((a["id"], s["id"])) for a in assignments] for s in students]
    classes = []
    for s in students:
        there = [present.get((day, s["id"])) for day in days]
        held, attended = len(there) - there.count(None), there.count(True)
        # Rounded down, as on the website
        classes.append([held, attended, 100 * attended // held if held else None]
                       + [{True: "P", False: "A", None: None}[one] for one in there])

    made = io.BytesIO()
    # Names and titles are always text. "=1+1" must not become a formula
    with xlsxwriter.Workbook(made, {"in_memory": True, "strings_to_formulas": False,
                                    "strings_to_urls": False}) as book:
        _sheet(book, "Marks", first, who, results, 18)
        _sheet(book, "Attendance", ["Classes", "Attended", "Attendance %"]
               + [f"{day:%d %b %Y}" for day in days], who, classes, 13)
    return made.getvalue()


def _work(row):
    if row["submitted_at"] is None:
        return "Not handed in"
    return "Handed in" if row["marks"] is None else float(row["marks"])


def _heading(item):
    day = f"{item['day']:%d %b %Y}" if item["day"] else ""
    highest = f"out of {float(item['max_marks']):g}" if item["max_marks"] is not None else ""
    return "\n".join(filter(None, (item["title"], day, highest)))


def _sheet(book, name, headings, who, rows, width):
    sheet = book.add_worksheet(name)
    bold = book.add_format({"bold": True, "text_wrap": True, "valign": "top"})
    sheet.set_column(0, 0, 14)
    sheet.set_column(1, 1, 28)
    if headings:
        sheet.set_column(2, 1 + len(headings), width)
    sheet.write_row(0, 0, ["Roll number", "Name", *headings], bold)
    for number, row in enumerate(rows, 1):
        sheet.write_row(number, 0, [*who[number - 1], *row])
    sheet.freeze_panes(1, 2)
