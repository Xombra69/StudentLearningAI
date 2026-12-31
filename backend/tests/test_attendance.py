"""Faculty mark who was absent on a day, and each student sees their own total."""
from datetime import timedelta

import pytest

from app.utils import clock
from tests.database import root
from tests.test_courses import course, join  # noqa: F401  (fixtures)
from tests.test_sign_in import add_user, as_, fake, people  # noqa: F401

MONDAY, TUESDAY, WEDNESDAY = "2026-01-05", "2026-01-06", "2026-01-07"


@pytest.fixture
def ids(as_, people, course):  # noqa: F811
    second = add_user("Second", "student")
    add_user("Colleague", "faculty")
    join(as_, course, "student", "second", "teacher")
    return {"Student": people["Student"], "Second": second or root(
        "SELECT id FROM app.users WHERE name = 'Second'")[0]["id"]}


def save(as_, course, day, *entries, who="Teacher"):  # noqa: F811
    return as_(who, "PUT", f"/teaching/courses/{course}/attendance", json={
        "day": day, "entries": [{"student_id": s, "present": p} for s, p in entries]})


def mine(as_, who="Student"):  # noqa: F811
    return as_(who, "GET", "/my-courses").json()[0]["attendance"]


def test_students_see_their_own_total(as_, course, ids):  # noqa: F811
    url = f"/teaching/courses/{course}/attendance?day={MONDAY}"
    empty = as_("Teacher", "GET", url).json()
    assert (empty["saved"], empty["days"]) == (False, [])
    assert [s["present"] for s in empty["students"]] == [None, None]
    assert mine(as_) == {"attended": 0, "held": 0}
    for day, here in ((MONDAY, True), (TUESDAY, True), (WEDNESDAY, False)):
        done = save(as_, course, day, (ids["Student"], here), (ids["Second"], True))
        assert done.status_code == 200, done.text
    assert mine(as_) == {"attended": 2, "held": 3}
    assert mine(as_, "Second") == {"attended": 3, "held": 3}
    seen = as_("Teacher", "GET", url).json()
    assert (seen["saved"], seen["days"]) == (True, [WEDNESDAY, TUESDAY, MONDAY])
    assert {s["name"]: (s["present"], s["attended"], s["held"]) for s in seen["students"]} == {
        "Student": (True, 2, 3), "Second": (True, 3, 3)}


def test_corrections_are_logged(as_, course, ids):  # noqa: F811
    save(as_, course, MONDAY, (ids["Student"], False), (ids["Second"], True))
    assert root("SELECT 1 FROM app.audit_logs WHERE record = 'attendance'") == []
    save(as_, course, MONDAY, (ids["Student"], True), (ids["Second"], True))
    save(as_, course, MONDAY, (ids["Second"], None))        # clears one record
    assert mine(as_) == {"attended": 1, "held": 1} and mine(as_, "Second")["held"] == 0
    lines = as_("Admin", "GET", "/admin/activity").json()["entries"]
    changes = [line["changes"] for line in lines if "ttendance" in line["changes"][0]]
    assert changes == [["Attendance of 5 Jan 2026 removed: present"],
                       ["Attendance of 5 Jan 2026 changed: absent → present"]]


def test_a_day_saved_by_mistake_is_removed(as_, course, ids):  # noqa: F811
    save(as_, course, MONDAY, (ids["Student"], False))
    save(as_, course, TUESDAY, (ids["Student"], True))
    url = f"/teaching/courses/{course}/attendance?day={MONDAY}"
    left = as_("Teacher", "DELETE", url).json()
    assert (left["saved"], left["days"]) == (False, [TUESDAY])
    assert mine(as_) == {"attended": 1, "held": 1}


def test_what_is_refused(as_, people, course, ids):  # noqa: F811
    student = ids["Student"]
    tomorrow = (clock.today() + timedelta(days=1)).isoformat()
    assert save(as_, course, tomorrow, (student, True)).status_code == 409
    assert save(as_, course, clock.today().isoformat(), (student, True)).status_code == 200
    assert save(as_, course, MONDAY, (student, True), (people["Outsider"], True)).status_code == 409
    assert root("SELECT 1 FROM app.attendance WHERE day = %s", (MONDAY,)) == []     # all or nothing
    assert save(as_, course, MONDAY).status_code == 422
    assert save(as_, course, "yesterday", (student, True)).status_code == 422
    url = f"/teaching/courses/{course}/attendance?day={MONDAY}"
    for who, status in (("Colleague", 404), ("Student", 403), ("Admin", 403)):
        assert save(as_, course, MONDAY, (student, True), who=who).status_code == status
        for method in ("GET", "DELETE"):
            assert as_(who, method, url).status_code == status
    # A student with records stays in the course
    gone = as_("Admin", "DELETE", f"/admin/courses/{course}/people/{student}")
    assert gone.status_code == 409


def test_the_days_on_the_dashboard(as_, course, ids):  # noqa: F811
    root("UPDATE app.student_profiles SET roll_number = 'CS001', year = 2 WHERE user_id = %s",
         (ids["Student"],))
    save(as_, course, MONDAY, (ids["Student"], True), (ids["Second"], True))
    save(as_, course, TUESDAY, (ids["Student"], False), (ids["Second"], True))
    seen = as_("Student", "GET", "/dashboard").json()
    assert (seen["roll_number"], seen["year"]) == ("CS001", 2)
    assert seen["attendance"] == [{"day": MONDAY, "attended": 1, "held": 1},
                                  {"day": TUESDAY, "attended": 0, "held": 1}]
    assert (seen["quizzes"], seen["average"], seen["streak"], seen["best_streak"]) == (0, None, 0, 0)
    assert as_("Teacher", "GET", "/dashboard").status_code == 403
