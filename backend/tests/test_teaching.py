"""Faculty enter marks and hand-ins, and students see only what was published."""
import pytest

from tests.database import root
from tests.test_courses import EXAM, course, join  # noqa: F401  (fixtures)
from tests.test_sign_in import add_user, as_, fake, people  # noqa: F401

HOMEWORK = {"title": "Essay", "instructions": "Two pages", "due_at": "2026-01-10T18:00",
            "max_marks": 10}


@pytest.fixture
def exam(as_, people, course):  # noqa: F811
    add_user("Second", "student")
    add_user("Colleague", "faculty")
    join(as_, course, "student", "second", "teacher")
    return as_("Admin", "POST", f"/admin/courses/{course}/exams", json=EXAM).json()["exams"][0]["id"]


def mark(as_, exam, *entries, who="Teacher"):  # noqa: F811
    return as_(who, "PUT", f"/teaching/exams/{exam}/marks", json={
        "entries": [{"student_id": s, "marks": None if m == "absent" else m,
                     "absent": m == "absent"} for s, m in entries]})


def mine(as_, who="Student"):  # noqa: F811
    return as_(who, "GET", "/my-courses").json()[0]


def test_marks_are_seen_only_after_publishing(as_, people, exam):  # noqa: F811
    student = people["Student"]
    saved = mark(as_, exam, (student, 24.5)).json()
    assert {s["name"]: s["marks"] for s in saved["students"]} == {"Student": 24.5, "Second": None}
    seen = mine(as_)["exams"][0]
    assert (seen["marks"], seen["published"], seen["max_marks"]) == (None, False, 30)
    url = f"/teaching/exams/{exam}/publish"
    assert as_("Teacher", "POST", url, json={"published": True}).status_code == 200
    assert (mine(as_)["exams"][0]["marks"], mine(as_)["exams"][0]["published"]) == (24.5, True)
    assert mine(as_, "Second")["exams"][0]["published"] is False
    mark(as_, exam, (student, "absent"))                    # a correction shows at once
    assert (mine(as_)["exams"][0]["marks"], mine(as_)["exams"][0]["absent"]) == (None, True)
    as_("Teacher", "POST", url, json={"published": False})
    assert mine(as_)["exams"][0]["published"] is False
    log = root("SELECT actor_id FROM app.audit_logs WHERE record = 'exam_marks'")
    assert len(log) == 4 and {r["actor_id"] for r in log} == {people["Teacher"]}


def test_marks_can_be_cleared_and_are_checked(as_, people, exam):  # noqa: F811
    student = people["Student"]
    too_high = mark(as_, exam, (student, 10), (student, 31))
    assert too_high.status_code == 409 and "highest mark is 30" in too_high.json()["detail"]
    assert root("SELECT 1 FROM app.exam_marks") == []       # all or nothing
    assert mark(as_, exam, (people["Outsider"], 1)).status_code == 409
    for wrong in (-1, 1.1):
        assert mark(as_, exam, (student, wrong)).status_code == 422
    both = {"entries": [{"student_id": student, "marks": 1, "absent": True}]}
    assert as_("Teacher", "PUT", f"/teaching/exams/{exam}/marks", json=both).status_code == 422
    mark(as_, exam, (student, 0))
    assert mark(as_, exam, (student, None)).json()["students"][0]["marks"] is None
    assert root("SELECT 1 FROM app.exam_marks") == []


@pytest.fixture
def homework(as_, course, exam):  # noqa: F811
    made = as_("Teacher", "POST", f"/teaching/courses/{course}/assignments", json=HOMEWORK)
    assert made.status_code == 201, made.text
    return made.json()["assignments"][0]["id"]


def hand_in(as_, homework, student, handed_in, **more):  # noqa: F811
    return as_("Teacher", "PUT", f"/teaching/assignments/{homework}/hand-ins",
               json={"entries": [{"student_id": student, "handed_in": handed_in, **more}]})


def test_assignments(as_, people, homework):  # noqa: F811
    student, url = people["Student"], f"/teaching/assignments/{homework}"
    seen = mine(as_)["assignments"][0]
    assert (seen["title"], seen["due_at"][:16], seen["past"], seen["handed_in"]) == (
        "Essay", "2026-01-10T18:00", True, None)
    assert hand_in(as_, homework, student, False, marks=5).status_code == 409
    assert hand_in(as_, homework, student, True, marks=11).status_code == 409
    saved = hand_in(as_, homework, student, True, marks=8, feedback="Good").json()
    assert {s["name"]: s["handed_in"] for s in saved["students"]} == {"Student": True, "Second": None}
    assert mine(as_)["assignments"][0]["feedback"] == ""
    as_("Teacher", "POST", url + "/publish", json={"published": True})
    seen = mine(as_)["assignments"][0]
    assert (seen["marks"], seen["feedback"], seen["handed_in"]) == (8, "Good", True)
    for highest in (7, None):
        assert as_("Teacher", "PUT", url, json={**HOMEWORK, "max_marks": highest}).status_code == 409
    changed = as_("Teacher", "PUT", url, json={**HOMEWORK, "title": "Long essay"}).json()
    assert changed["assignments"][0]["title"] == "Long essay"
    assert as_("Teacher", "DELETE", url).status_code == 409
    hand_in(as_, homework, student, None)
    assert as_("Teacher", "DELETE", url).json()["assignments"] == []
    assert len(root("SELECT 1 FROM app.audit_logs WHERE record = 'assignment_submissions'")) == 3


def test_an_assignment_without_marks(as_, people, homework):  # noqa: F811
    as_("Teacher", "PUT", f"/teaching/assignments/{homework}", json={**HOMEWORK, "max_marks": None})
    assert hand_in(as_, homework, people["Student"], True, marks=1).status_code == 409
    assert hand_in(as_, homework, people["Student"], True).status_code == 200
    zone = {**HOMEWORK, "due_at": "2026-01-10T18:00Z"}
    assert as_("Teacher", "PUT", f"/teaching/assignments/{homework}", json=zone).status_code == 422


def test_the_support_list(as_, people, course, exam, homework):  # noqa: F811
    student = people["Student"]

    def reasons():
        listed = as_("Teacher", "GET", f"/teaching/courses/{course}").json()["support"]
        return {s["name"]: s["reasons"] for s in listed}

    assert reasons() == {}                                  # nothing recorded, nobody listed
    mark(as_, exam, (student, 12))
    assert reasons() == {}                                  # exactly 40%
    mark(as_, exam, (student, 11.75))
    assert reasons() == {"Student": ["Average 39.2%, below 40%"]}
    hand_in(as_, homework, student, True, marks=9)
    assert reasons() == {}                                  # assignments count too

    mark(as_, exam, (student, "absent"))
    second = as_("Admin", "POST", f"/admin/courses/{course}/exams",
                 json={**EXAM, "name": "Mid 2"}).json()["exams"][1]["id"]
    assert reasons() == {}
    mark(as_, second, (student, "absent"))
    assert reasons() == {"Student": ["Absent from 2 exams"]}

    hand_in(as_, homework, student, False)
    for due in ("2026-01-11T18:00", "2099-01-01T18:00"):    # the second is not due yet
        made = as_("Teacher", "POST", f"/teaching/courses/{course}/assignments",
                   json={**HOMEWORK, "due_at": due}).json()["assignments"]
        hand_in(as_, next(a["id"] for a in made if a["due_at"].startswith(due)), student, False)
    assert reasons() == {"Student": ["Absent from 2 exams", "Did not hand in 2 assignments"]}


def test_nobody_else_reaches_the_course(as_, people, course, exam, homework):  # noqa: F811
    entries = {"entries": [{"student_id": people["Student"], "marks": 1}]}
    given = {"entries": [{"student_id": people["Student"], "handed_in": True}]}
    calls = [("GET", f"/teaching/courses/{course}", None),
             ("POST", f"/teaching/courses/{course}/assignments", HOMEWORK)]
    for base, name, body in ((f"/teaching/exams/{exam}", "/marks", entries),
                             (f"/teaching/assignments/{homework}", "/hand-ins", given)):
        calls += [("GET", base + name, None), ("PUT", base + name, body),
                  ("POST", base + "/publish", {"published": True})]
    calls += [("PUT", f"/teaching/assignments/{homework}", HOMEWORK),
              ("DELETE", f"/teaching/assignments/{homework}", None)]
    for method, url, body in calls:
        for who, status in (("Colleague", 404), ("Student", 403), ("Admin", 403)):
            assert as_(who, method, url, json=body).status_code == status, (who, method, url)
    assert as_("Colleague", "GET", "/teaching/courses").json() == []
    assert as_("Outsider", "GET", "/my-courses").json() == []
    assert as_("Teacher", "GET", "/my-courses").status_code == 403
