"""Photos of students: who sees them, and what is accepted."""
import pytest

from tests.database import root
from tests.test_courses import course, join  # noqa: F401  (fixtures)
from tests.test_sign_in import add_user, as_, fake, people  # noqa: F401


def jpeg(width=256, height=256, extra=b""):
    return (b"\xff\xd8\xff\xe0\x00\x04ab\xff\xc0\x00\x0b\x08" + height.to_bytes(2) + width.to_bytes(2)
            + b"\x01\x01\x11\x00" + extra + b"\xff\xd9")


def send(as_, data, who="Student"):  # noqa: F811
    return as_(who, "PUT", "/me/photo", files={"file": ("me.jpg", data)})


@pytest.fixture
def photo(as_, course, fake):  # noqa: F811
    add_user("Second", "student")
    fake.accounts["Student"] = {"email": "student@test.invalid", "disabled": False}
    join(as_, course, "student", "second")
    answer = send(as_, jpeg())
    assert answer.status_code == 200, answer.text
    return answer.json()["photo"]


def opened(as_, who, photo):  # noqa: F811
    return as_(who, "GET", f"/photos/{photo}").status_code


def test_choosing_replacing_and_going_back(as_, photo):  # noqa: F811
    answer = as_("Student", "GET", f"/photos/{photo}")
    assert (answer.content, answer.headers["content-type"]) == (jpeg(), "image/jpeg")
    new = send(as_, jpeg(100, 100)).json()["photo"]
    assert new != photo and as_("Student", "GET", "/me").json()["photo"] == new
    assert (opened(as_, "Student", photo), opened(as_, "Student", new)) == (404, 200)
    assert as_("Student", "PATCH", "/me", json={"notice_seen": True}).json()["photo"] == new
    changed = as_("Student", "PATCH", "/me", json={"avatar": "owl"}).json()
    assert (changed["avatar"], changed["photo"]) == ("owl", None)
    assert root("SELECT count(*) AS n FROM app.profile_photos")[0]["n"] == 0


@pytest.mark.parametrize("bad", [b"", b"<svg onload=alert(1)>", b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff",
                                 jpeg(60000, 60000), jpeg(0, 9), jpeg(extra=b"a" * 102400)])
def test_only_small_photos(as_, people, bad):  # noqa: F811
    assert send(as_, bad).status_code in (400, 409, 422)
    assert as_("Student", "GET", "/me").json()["photo"] is None


def test_who_sees_it(as_, people, photo):  # noqa: F811
    seen = {who: opened(as_, who, photo) for who in ("Second", "Teacher", "Admin", "Outsider", "Rival")}
    assert seen == {"Second": 404, "Teacher": 404, "Admin": 200, "Outsider": 404, "Rival": 404}
    as_("Second", "PUT", "/leaderboards", json={"joined": True})
    assert opened(as_, "Second", photo) == 404                  # the student has not joined
    as_("Student", "PUT", "/leaderboards", json={"joined": True})
    assert opened(as_, "Second", photo) == 200
    rows = as_("Second", "GET", "/leaderboards").json()["boards"][0]["rows"]
    assert {r["name"]: r["photo"] for r in rows} == {"Student": photo, "Second": None}
    as_("Second", "PUT", "/leaderboards", json={"joined": False})
    assert opened(as_, "Second", photo) == 404
    assert as_("Student", "GET", "/photos/nonsense").status_code == 404
    for who in ("Teacher", "Admin"):
        assert send(as_, jpeg(), who).status_code == 403


def test_administrators_can_remove_it(as_, people, photo):  # noqa: F811
    listed = {p["name"]: p["photo"] for p in as_("Admin", "GET", "/admin/people").json()}
    assert (listed["Student"], listed["Second"]) == (photo, None)
    path = f"/admin/people/{people['Student']}/photo"
    for who in ("Teacher", "Second"):
        assert as_(who, "DELETE", path).status_code == 403
    assert as_("Rival", "DELETE", path).status_code == 404
    assert opened(as_, "Student", photo) == 200
    answer = as_("Admin", "DELETE", path)
    assert (answer.status_code, answer.json()["photo"]) == (200, None)
    assert opened(as_, "Student", photo) == 404


def test_it_goes_with_the_study_data(as_, people, photo):  # noqa: F811
    from app.services import departed
    as_("Admin", "PATCH", f"/admin/people/{people['Student']}", json={"active": False})
    assert departed.erase_due() == 0
    assert root("SELECT count(*) AS n FROM app.profile_photos")[0]["n"] == 1
    root("UPDATE app.users SET deactivated_at = now() - interval '91 days' WHERE name = 'Student'")
    assert departed.erase_due() == 1
    assert root("SELECT count(*) AS n FROM app.profile_photos")[0]["n"] == 0
