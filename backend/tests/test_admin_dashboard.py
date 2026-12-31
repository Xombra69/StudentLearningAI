"""The first page of an administrator."""
from tests.database import root
from tests.test_courses import course  # noqa: F401  (fixtures)
from tests.test_institution import CLASS, ids  # noqa: F401
from tests.test_sign_in import as_, fake, people  # noqa: F401
from tests.test_teaching import exam, mark  # noqa: F401


def seen(as_, who="Admin"):  # noqa: F811
    response = as_(who, "GET", "/admin/dashboard")
    assert response.status_code == 200, response.text
    return response.json()


def test_what_is_missing(as_, ids, course):  # noqa: F811
    page = seen(as_)
    assert (page["students"], page["faculty"], page["subjects"], page["programmes"]) == (5, 2, 1, 0)
    assert (page["people"], page["can_sign_in"], page["with_faculty"]) == (8, 8, 1)
    assert {m["kind"]: m["count"] for m in page["missing"]} == {"record": 5, "department": 2}
    assert [f["name"] for f in page["missing"][0]["first"]] == ["Fifth", "Fourth", "Second"]
    assert page["exams"][0]["title"].startswith("Exam: Mid 1, ")

    root("UPDATE app.student_profiles SET roll_number = user_id::text, year = 1")
    root("UPDATE app.faculty_profiles SET department = 'Physics'")
    assert seen(as_)["missing"] == []
    root("UPDATE app.users SET firebase_uid = NULL WHERE name = 'Fifth'")
    root("INSERT INTO app.courses (institution_id, code, name) "
         "SELECT institution_id, 'X1', 'Empty' FROM app.courses LIMIT 1")
    page = seen(as_)
    assert [(m["kind"], m["count"], m["first"][0]["name"]) for m in page["missing"]] == [
        ("sign_in", 1, "Fifth"), ("faculty", 1, "Empty"), ("students", 1, "Empty")]
    assert (page["can_sign_in"], page["with_faculty"], page["subjects"]) == (7, 1, 2)
    root("UPDATE app.users SET active = false WHERE name = 'Fifth'")        # no longer needs one
    assert "sign_in" not in [m["kind"] for m in seen(as_)["missing"]]


def test_small_groups_stay_hidden(as_, ids, course, exam):  # noqa: F811
    mark(as_, exam, *[(ids[name], 15) for name in CLASS[:4]])
    page = seen(as_)
    assert (page["exam_average"], page["support"]) == (None, None)
    assert len(page["changes"]) == 3
    mark(as_, exam, (ids["Fifth"], 30))
    page = seen(as_)
    assert (page["exam_average"], page["support"]) == (60, 0)
    assert "Fifth" in page["changes"][0]["about"]


def test_only_their_own_institution(as_, ids, course, exam):  # noqa: F811
    page = seen(as_, "Rival")
    assert (page["students"], page["faculty"], page["subjects"], page["exams"]) == (1, 0, 0, [])
    assert [m["first"] for m in page["missing"]] == [[{"id": ids["Outsider"], "name": "Outsider"}]]
    for who in ("Student", "Teacher"):
        assert as_(who, "GET", "/admin/dashboard").status_code == 403
