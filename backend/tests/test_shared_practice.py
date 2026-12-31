"""A student chooses to share a subject's practice results with a course."""
from datetime import timedelta

import pytest

from app.database import db
from app.utils import clock
from tests.database import root
from tests.test_courses import course, join  # noqa: F401  (fixtures)
from tests.test_sign_in import add_user, as_, fake, people  # noqa: F401


@pytest.fixture
def subject(as_, people, course):  # noqa: F811
    add_user("Colleague", "faculty")
    join(as_, course, "student", "teacher")
    student = people["Student"]
    made = db.add_subject(student, "My secret name")
    db.add_quiz_result(student, "Loops", 1, 5, [("Private question", "a", "b")], made)
    db.add_quiz_result(student, "loops", 2, 5, [], made)
    db.add_quiz_result(student, "Lists", 5, 5, [], made)
    db.add_quiz_result(student, "Elsewhere", 0, 5, [], db.add_subject(student, "Other"))
    db.add_quiz_result(student, "No subject", 0, 5, [])
    now = clock.now()
    task = db.add_task(student, "Private task", (now + timedelta(days=5)).date().isoformat(), 90, made)
    db.replace_planned_for(student, [task], [
        {"task_id": task, "minutes": minutes, "topic": "Loops",
         "start_time": (now + timedelta(hours=hours)).isoformat(timespec="minutes")}
        for hours, minutes in ((-200, 20), (-30, 25), (-5, 30), (5, 35))])
    done = next(s for s in db.get_sessions(student) if s["minutes"] == 30)
    db.complete_session(student, done["id"])
    return made


def share(as_, subject, course_id, who="Student"):  # noqa: F811
    return as_(who, "PATCH", f"/subjects/{subject}", json={"course_id": course_id})


def seen(as_, course):  # noqa: F811
    answer = as_("Teacher", "GET", f"/teaching/courses/{course}/practice")
    assert answer.status_code == 200, answer.text
    return answer.json()


def test_nothing_is_shared_until_the_student_chooses(as_, people, course, subject):  # noqa: F811
    assert seen(as_, course) == []
    changed = share(as_, subject, course).json()
    assert (changed["course_id"], changed["course"]) == (course, "CS101")
    # Only the linked subject, without its name, its tasks or any question
    assert seen(as_, course) == [{
        "id": people["Student"], "name": "Student", "roll_number": None,
        "minutes": 30, "days": 1, "missed": 1, "quizzes": 3,
        "topics": [{"topic": "loops", "percent": 30, "level": "Weak", "quizzes": 2},
                   {"topic": "Lists", "percent": 100, "level": "Strong", "quizzes": 1}]}]
    # Changing something else keeps the choice
    renamed = as_("Student", "PATCH", f"/subjects/{subject}", json={"name": "New"}).json()
    assert renamed["course_id"] == course
    stopped = share(as_, subject, None).json()
    assert (stopped["course_id"], stopped["course"]) == (None, None)
    assert seen(as_, course) == []


def test_old_results_do_not_count_for_the_week(as_, course, subject):  # noqa: F811
    share(as_, subject, course)
    root("UPDATE app.quiz_attempts SET submitted_at = now() - interval '8 days'")
    root("UPDATE app.study_sessions SET completed_at = now() - interval '8 days' WHERE status = 'done'")
    found = seen(as_, course)[0]
    assert (found["minutes"], found["days"], found["quizzes"], len(found["topics"])) == (0, 0, 0, 2)


def test_a_student_who_did_nothing_is_still_listed(as_, people, course):  # noqa: F811
    join(as_, course, "student", "teacher")
    share(as_, db.add_subject(people["Student"], "Empty"), course)
    found = seen(as_, course)[0]
    assert (found["minutes"], found["missed"], found["topics"]) == (0, 0, [])


def test_sharing_ends_with_the_course_or_the_account(as_, people, course, subject):  # noqa: F811
    share(as_, subject, course)
    root("UPDATE app.users SET active = false WHERE id = %s", (people["Student"],))
    assert seen(as_, course) == []
    root("UPDATE app.users SET active = true WHERE id = %s", (people["Student"],))
    assert len(seen(as_, course)) == 1
    left = as_("Admin", "DELETE", f"/admin/courses/{course}/people/{people['Student']}")
    assert left.status_code == 200, left.text
    join(as_, course, "student")        # coming back does not switch it on again
    assert seen(as_, course) == []


def test_only_own_subjects_and_own_courses(as_, people, course, subject):  # noqa: F811
    other = as_("Admin", "POST", "/admin/courses",
                json={"code": "X", "name": "Not mine", "term": ""}).json()["id"]
    refused = share(as_, subject, other)
    assert refused.status_code == 409 and "do not take this subject" in refused.json()["detail"]
    assert share(as_, subject, course, "Outsider").status_code == 404
    share(as_, subject, course)
    url = f"/teaching/courses/{course}/practice"
    for who, status in (("Colleague", 404), ("Student", 403), ("Admin", 403), ("Outsider", 403)):
        assert as_(who, "GET", url).status_code == status, who
