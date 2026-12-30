"""Students hear about new work and published results, without the marks themselves."""
from tests.database import root
from tests.test_class_quizzes import hand_in as answer
from tests.test_class_quizzes import india, quiz, teach  # noqa: F401  (fixtures)
from tests.test_courses import course, join  # noqa: F401
from tests.test_sign_in import add_user, as_, fake, people  # noqa: F401
from tests.test_teaching import HOMEWORK, exam, hand_in, homework, mark  # noqa: F401


def news(as_, who="Student"):  # noqa: F811
    answer = as_(who, "GET", "/notifications")
    assert answer.status_code == 200, answer.text
    return answer.json()


def titles(as_, who="Student"):  # noqa: F811
    return [n["title"] for n in news(as_, who)["items"]]


def test_a_published_exam_result(as_, people, exam):  # noqa: F811
    student, url = people["Student"], f"/teaching/exams/{exam}/publish"
    mark(as_, exam, (student, 24.5))
    assert news(as_) == {"unread": 0, "items": []}              # not published yet
    as_("Teacher", "POST", url, json={"published": True})
    item = news(as_)["items"][0]
    assert (item["title"], item["body"], item["link"], item["read"]) == (
        "Your result is available: Mid 1", "CS101", "/marks", False)
    mark(as_, exam, (student, 24.5))
    assert len(titles(as_)) == 1                                # saved again, nothing changed
    mark(as_, exam, (student, 26))
    assert titles(as_) == ["Your result was changed: Mid 1", "Your result is available: Mid 1"]
    assert "24" not in str(titles(as_)) and "26" not in str(titles(as_))
    assert titles(as_, "Second") == titles(as_, "Outsider") == []
    as_("Teacher", "POST", url, json={"published": False})
    assert titles(as_) == []                                    # hidden again
    as_("Teacher", "POST", url, json={"published": True})
    assert titles(as_) == ["Your result is available: Mid 1"]


def test_assignments(as_, people, course, homework):  # noqa: F811
    assert titles(as_) == []                                    # its date had already passed
    made = as_("Teacher", "POST", f"/teaching/courses/{course}/assignments",
               json={**HOMEWORK, "title": "Poem", "due_at": "2099-01-05T18:00"}).json()["assignments"]
    poem = next(a["id"] for a in made if a["title"] == "Poem")
    assert [(n["title"], n["body"]) for n in news(as_, "Second")["items"]] == [
        ("New assignment: Poem", "CS101 · due 5 Jan, 18:00")]
    hand_in(as_, homework, people["Student"], True, marks=8, feedback="Private words")
    as_("Teacher", "POST", f"/teaching/assignments/{homework}/publish", json={"published": True})
    assert titles(as_) == ["Your result is available: Essay", "New assignment: Poem"]
    hand_in(as_, homework, people["Student"], True, marks=8, feedback="Other private words")
    assert titles(as_)[0] == "Your result was changed: Essay"
    assert "rivate" not in str(news(as_))
    as_("Teacher", "DELETE", f"/teaching/assignments/{poem}")
    assert titles(as_, "Second") == []


def test_class_quizzes(as_, quiz, teach):  # noqa: F811
    assert titles(as_) == []
    teach("open", opens_at=india(hours=1), closes_at=india(hours=2))
    item = news(as_)["items"][0]
    assert (item["title"], item["link"]) == ("New class quiz: Loops", f"/class-quiz?id={quiz}")
    assert item["body"].startswith("CS101 · opens ") and ", closes " in item["body"]
    teach("draft")
    assert titles(as_) == []
    teach("open")
    assert [n["body"] for n in news(as_)["items"]] == ["CS101"]
    assert answer(as_, quiz, "a", "b").status_code == 200
    teach("close")
    teach("publish", published=True)
    assert titles(as_) == ["Your class quiz result is available: Loops", "New class quiz: Loops"]
    assert titles(as_, "Second") == ["New class quiz: Loops"]   # did not take it
    teach("publish", published=False)
    assert titles(as_) == ["New class quiz: Loops"]


def test_marking_as_read(as_, people, course, exam):  # noqa: F811
    for title in ("One", "Two", "Three"):
        as_("Teacher", "POST", f"/teaching/courses/{course}/assignments",
            json={**HOMEWORK, "title": title, "due_at": "2099-01-05T18:00"})
    seen = news(as_)
    assert seen["unread"] == 3
    assert as_("Student", "POST", "/notifications/read",
               json={"up_to": seen["items"][1]["id"]}).status_code == 204
    after = news(as_)
    assert (after["unread"], [n["read"] for n in after["items"]]) == (1, [False, True, True])
    assert news(as_, "Second")["unread"] == 3
    assert as_("Teacher", "GET", "/notifications").status_code == 403


def test_someone_switched_off_gets_nothing(as_, people, course, exam):  # noqa: F811
    root("UPDATE app.users SET active = false WHERE id = %s", (people["Student"],))
    as_("Teacher", "POST", f"/teaching/courses/{course}/assignments",
        json={**HOMEWORK, "due_at": "2099-01-05T18:00"})
    told = root("SELECT u.name FROM app.notifications n JOIN app.users u ON u.id = n.user_id")
    assert [r["name"] for r in told] == ["Second"]
