"""What waits for a teacher, on their first page."""
from tests.database import root
from tests.test_courses import course  # noqa: F401  (fixtures)
from tests.test_sign_in import as_, fake, people  # noqa: F401
from tests.test_teaching import exam, hand_in, homework, mark  # noqa: F401


def seen(as_, who="Teacher"):  # noqa: F811
    response = as_(who, "GET", "/teaching/dashboard")
    assert response.status_code == 200, response.text
    return response.json()


def kinds(page):
    return [(t["kind"], t["title"], t["count"]) for t in page["tasks"]]


def test_work_moves_from_grading_to_publishing(as_, people, course, exam, homework):  # noqa: F811
    root("UPDATE app.faculty_profiles SET department = 'Computing' WHERE user_id = %s",
         (people["Teacher"],))
    second = root("SELECT id FROM app.users WHERE name = 'Second'")[0]["id"]
    page = seen(as_)
    assert (page["department"], page["subjects"], page["students"]) == ("Computing", 1, 2)
    assert (page["tasks"], page["handed_in"], page["attendance"]) == ([], 0, [])
    assert page["events"] == [{"day": "2026-01-10", "title": "Assignment due: Essay"},
                              {"day": "2027-02-01", "title": "Exam: Mid 1"}]
    hand_in(as_, homework, people["Student"], True)
    hand_in(as_, homework, second, False)                   # nothing to grade
    page = seen(as_)
    assert kinds(page) == [("grade", "Essay", 1)] and (page["graded"], page["handed_in"]) == (0, 1)
    hand_in(as_, homework, people["Student"], True, marks=8)
    mark(as_, exam, (second, 3))
    page = seen(as_)
    assert kinds(page) == [("publish_exam", "Mid 1", 1), ("publish_assignment", "Essay", 1)]
    assert (page["graded"], page["support"]) == (1, 1)      # 3 of 30 is a low average
    for url in (f"/teaching/exams/{exam}/publish", f"/teaching/assignments/{homework}/publish"):
        assert as_("Teacher", "POST", url, json={"published": True}).status_code == 200
    assert seen(as_)["tasks"] == []


def test_quizzes_and_attendance(as_, people, course, exam):  # noqa: F811
    made = as_("Teacher", "POST", f"/teaching/courses/{course}/quizzes", json={"topic": "Loops"}).json()
    page = seen(as_)
    assert kinds(page) == [("draft_quiz", "Loops", 0)] and page["tasks"][0]["id"] == made["id"]
    assert (page["quizzes"], page["open_quizzes"]) == (1, 0)
    as_("Teacher", "PUT", f"/teaching/courses/{course}/attendance", json={
        "day": "2026-01-05", "entries": [{"student_id": people["Student"], "present": True}]})
    assert seen(as_)["attendance"] == [{"day": "2026-01-05", "courses": ["CS101"]}]


def test_nobody_sees_the_subjects_of_others(as_, people, course, exam, homework):  # noqa: F811
    hand_in(as_, homework, people["Student"], True)
    page = seen(as_, "Colleague")
    assert (page["subjects"], page["students"], page["handed_in"], page["quizzes"]) == (0, 0, 0, 0)
    assert page["tasks"] == page["events"] == page["attendance"] == []
    for who in ("Student", "Admin"):
        assert as_(who, "GET", "/teaching/dashboard").status_code == 403
