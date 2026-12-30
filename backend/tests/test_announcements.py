"""Announcements reach the right students, and only the right people write them."""
import pytest

from tests.database import root
from tests.test_courses import COURSE, course, join  # noqa: F401  (fixtures)
from tests.test_notifications import news, titles
from tests.test_sign_in import add_user, as_, fake, people  # noqa: F401

TEXT = {"title": "No class", "body": "The lab is closed.\nRead chapter 2."}


@pytest.fixture
def joined(as_, course):  # noqa: F811
    add_user("Second", "student")
    add_user("Colleague", "faculty")
    join(as_, course, "student", "teacher")
    return course


def seen(as_, who):  # noqa: F811
    answer = as_(who, "GET", "/announcements")
    assert answer.status_code == 200, answer.text
    return [a["title"] for a in answer.json()]


def test_a_teacher_tells_their_course(as_, joined):  # noqa: F811
    made = as_("Teacher", "POST", "/announcements", json={**TEXT, "course_id": joined})
    assert made.status_code == 201, made.text
    item = as_("Student", "GET", "/announcements").json()[0]
    assert item == made.json()[0]
    assert (item["title"], item["body"], item["author"], item["course"]) == (
        "No class", TEXT["body"], "Teacher", "CS101 · Programming")
    told = news(as_)["items"][0]
    assert (told["title"], told["body"], told["link"]) == (
        "Announcement: No class", "CS101 · Teacher", "/announcements")
    assert seen(as_, "Admin") == seen(as_, "Teacher") == ["No class"]
    for other in ("Second", "Colleague", "Outsider", "Rival"):
        assert seen(as_, other) == [], other
    assert titles(as_, "Second") == titles(as_, "Outsider") == []


def test_an_administrator_tells_the_whole_college(as_, people, joined):  # noqa: F811
    add_user("Left", "student")
    root("UPDATE app.users SET active = false WHERE name = 'Left'")
    made = as_("Admin", "POST", "/announcements", json=TEXT).json()[0]
    assert (made["course"], made["course_id"], made["author"]) == (None, None, "Admin")
    for who in ("Student", "Second", "Teacher", "Colleague"):
        assert seen(as_, who) == ["No class"], who
    assert seen(as_, "Outsider") == seen(as_, "Rival") == []
    assert news(as_, "Second")["items"][0]["body"] == "Whole college · Admin"
    told = root("SELECT u.name FROM app.notifications n JOIN app.users u ON u.id = n.user_id")
    assert {r["name"] for r in told} == {"Student", "Second"}
    # An administrator may also write to one course
    as_("Admin", "POST", "/announcements", json={**TEXT, "title": "Room", "course_id": joined})
    assert seen(as_, "Student") == ["Room", "No class"] and seen(as_, "Second") == ["No class"]


def test_who_may_not_write(as_, joined):  # noqa: F811
    here = {**TEXT, "course_id": joined}
    for who, body, status in (("Student", here, 403), ("Student", TEXT, 403),
                              ("Teacher", TEXT, 409), ("Colleague", here, 404),
                              ("Rival", here, 404), ("Teacher", {**here, "title": " "}, 422),
                              ("Teacher", {**here, "body": " "}, 422),
                              ("Teacher", {**here, "author_id": 1}, 422)):
        assert as_(who, "POST", "/announcements", json=body).status_code == status, (who, body)
    assert root("SELECT 1 FROM app.announcements") == []


def test_removing_also_removes_the_notification(as_, joined):  # noqa: F811
    course_news = as_("Teacher", "POST", "/announcements",
                      json={**TEXT, "course_id": joined}).json()[0]["id"]
    college_news = as_("Admin", "POST", "/announcements", json=TEXT).json()[0]["id"]
    for who, number, status in (("Student", course_news, 403), ("Colleague", course_news, 404),
                                ("Rival", college_news, 404), ("Teacher", college_news, 404)):
        assert as_(who, "DELETE", f"/announcements/{number}").status_code == status, who
    assert len(titles(as_)) == 2
    assert as_("Teacher", "DELETE", f"/announcements/{course_news}").status_code == 204
    assert len(titles(as_)) == 1
    assert as_("Admin", "DELETE", f"/announcements/{college_news}").status_code == 204
    assert titles(as_) == [] and seen(as_, "Student") == []
