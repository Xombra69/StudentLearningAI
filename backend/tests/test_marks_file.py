"""The Excel file with the marks and attendance of a subject."""
import io
import zipfile

import openpyxl

from tests.database import root
from tests.test_courses import course  # noqa: F401  (fixtures)
from tests.test_sign_in import as_, fake, people  # noqa: F401
from tests.test_teaching import exam, hand_in, homework, mark  # noqa: F401


def sheets(as_, course):  # noqa: F811
    response = as_("Teacher", "GET", f"/teaching/courses/{course}/marks-file")
    assert response.status_code == 200, response.text
    assert "spreadsheetml" in response.headers["content-type"]
    book = openpyxl.load_workbook(io.BytesIO(response.content))
    return {s.title: [[c.value for c in row] for row in s.rows] for s in book}


def test_everything_is_in_the_file(as_, people, course, exam, homework):  # noqa: F811
    student = people["Student"]
    second = root("SELECT id FROM app.users WHERE name = 'Second'")[0]["id"]
    root("UPDATE app.student_profiles SET roll_number = CASE user_id WHEN %s THEN '007' ELSE '008' END",
         (student,))
    mark(as_, exam, (student, 24.5), (second, "absent"))
    hand_in(as_, homework, student, True, marks=8)
    hand_in(as_, homework, second, False)
    for day, there in (("2026-01-05", True), ("2026-01-06", True), ("2026-01-07", False)):
        saved = as_("Teacher", "PUT", f"/teaching/courses/{course}/attendance", json={
            "day": day, "entries": [{"student_id": student, "present": there}]})
        assert saved.status_code == 200, saved.text
    found = sheets(as_, course)
    head, one, two = found["Marks"]
    assert head[:2] == ["Roll number", "Name"] and "out of 30" in head[2]
    assert head[3] == "Essay\n10 Jan 2026\nout of 10"
    assert one == ["007", "Student", 24.5, 8]               # the zeros stay
    assert two == ["008", "Second", "Absent", "Not handed in"]
    assert found["Attendance"] == [
        ["Roll number", "Name", "Classes", "Attended", "Attendance %",
         "05 Jan 2026", "06 Jan 2026", "07 Jan 2026"],
        ["007", "Student", 3, 2, 66, "P", "P", "A"],
        ["008", "Second", 0, 0, None, None, None, None]]


def test_text_never_becomes_a_formula(as_, people, course, exam):  # noqa: F811
    root("UPDATE app.users SET name = '=1+1' WHERE id = %s", (people["Student"],))
    assert sheets(as_, course)["Marks"][1][1] == "=1+1"
    data = as_("Teacher", "GET", f"/teaching/courses/{course}/marks-file").content
    pages = zipfile.ZipFile(io.BytesIO(data))
    assert all(b"<f>" not in pages.read(n) for n in pages.namelist() if "worksheets/" in n)


def test_who_gets_the_file(as_, people, course, exam):  # noqa: F811
    url = f"/teaching/courses/{course}/marks-file"
    assert as_("Colleague", "GET", url).status_code == 404
    assert as_("Student", "GET", url).status_code == 403
    # Someone who left without any record is not listed
    root("UPDATE app.users SET active = false WHERE name = 'Second'")
    assert [row[1] for row in sheets(as_, course)["Marks"]] == ["Name", "Student"]
