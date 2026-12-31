"""Administrators design courses with subjects, and students register for them."""
import pytest

from tests.database import root
from tests.test_courses import EXAM, join
from tests.test_sign_in import add_user, as_, fake, people  # noqa: F401  (fixtures)
from tests.test_teaching import mark


@pytest.fixture
def bsc(as_):  # noqa: F811
    """A course with two subjects."""
    made = as_("Admin", "POST", "/admin/programmes", json={"name": "BSc Semester 1"})
    assert made.status_code == 201, made.text
    url = f"/admin/programmes/{made.json()['id']}"
    for code, name in (("CS1", "Programming"), ("MA1", "Maths")):
        made = as_("Admin", "POST", f"{url}/subjects", json={"code": code, "name": name})
        assert made.status_code == 201, made.text
    return made.json()


def offer(as_, who="Student"):  # noqa: F811
    return as_(who, "GET", "/registration").json()


def register(as_, course, *names, who="Student"):  # noqa: F811
    ids = [s["id"] for s in course["subject_list"] if s["name"] in names]
    return as_(who, "POST", f"/registration/{course['id']}", json={"subjects": ids})


def notes(as_, who="Student"):  # noqa: F811
    return [(s["name"], s["enrolled"]) for s in as_(who, "GET", "/subjects").json()]


def test_a_student_registers_and_gets_the_subjects(as_, bsc):  # noqa: F811
    assert [(s["name"], s["enrolled"]) for s in offer(as_)[0]["subjects"]] == [
        ("Maths", False), ("Programming", False)]
    assert notes(as_) == [] and as_("Student", "GET", "/my-courses").json() == []
    done = register(as_, bsc, "Maths").json()[0]
    assert done["registered"] and [s["enrolled"] for s in done["subjects"]] == [True, False]
    assert notes(as_) == [("Maths", True)]
    assert [c["name"] for c in as_("Student", "GET", "/my-courses").json()] == ["Maths"]
    register(as_, bsc, "Maths", "Programming")                  # the rest later, and nothing twice
    assert notes(as_) == [("Maths", True), ("Programming", True)]
    seen = as_("Admin", "GET", f"/admin/programmes/{bsc['id']}").json()
    assert (seen["students"], [p["name"] for p in seen["people"]]) == (1, ["Student"])


def test_only_what_is_offered_can_be_chosen(as_, bsc):  # noqa: F811
    other = as_("Admin", "POST", "/admin/courses", json={"code": "X", "name": "Hidden"}).json()["id"]
    url = f"/registration/{bsc['id']}"
    assert as_("Student", "POST", url, json={"subjects": [other]}).status_code == 409
    assert as_("Student", "POST", url, json={"subjects": []}).status_code == 422
    # Another college sees nothing, and cannot guess the number
    assert offer(as_, "Outsider") == [] and register(as_, bsc, "Maths", who="Outsider").status_code == 409
    assert as_("Teacher", "GET", "/registration").status_code == 403
    assert as_("Student", "GET", "/admin/programmes").status_code == 403
    closed = {"name": bsc["name"], "open": False}
    assert as_("Admin", "PUT", f"/admin/programmes/{bsc['id']}", json=closed).status_code == 200
    assert offer(as_) == [] and register(as_, bsc, "Maths").status_code == 409
    assert root("SELECT 1 FROM app.enrolments") == [] == root("SELECT 1 FROM app.registrations")


def test_administrators_register_students_with_every_subject(as_, people, bsc):  # noqa: F811
    url = f"/admin/programmes/{bsc['id']}"
    done = as_("Admin", "POST", f"{url}/people", json={"emails": [
        "student@test.invalid", "teacher@test.invalid", "nobody@test.invalid"]}).json()
    assert [p["email"][:7] for p in done["problems"]] == ["teacher", "nobody@"]
    assert notes(as_) == [("Maths", True), ("Programming", True)]
    # A subject added later reaches everybody who already registered
    changed = as_("Admin", "POST", f"{url}/subjects", json={"code": "PH1", "name": "Physics"}).json()
    assert len(notes(as_)) == 3
    maths = next(s["id"] for s in changed["subject_list"] if s["name"] == "Maths")
    assert as_("Admin", "DELETE", url).status_code == 409        # somebody is registered
    exam = as_("Admin", "POST", f"/admin/courses/{maths}/exams", json=EXAM).json()["exams"][0]["id"]
    join(as_, maths, "teacher")
    assert mark(as_, exam, (people["Student"], 20)).status_code == 200
    gone = f"{url}/people/{people['Student']}"
    assert as_("Admin", "DELETE", gone).status_code == 409 and len(notes(as_)) == 3
    mark(as_, exam, (people["Student"], None))
    assert as_("Admin", "DELETE", gone).json()["people"] == []
    # The subjects and their files stay with the student, who may now delete them
    assert {enrolled for _, enrolled in notes(as_)} == {False}
    assert as_("Admin", "DELETE", url).status_code == 204
    assert len(as_("Admin", "GET", "/admin/courses").json()) == 3


def test_a_subject_shared_by_two_courses(as_, people, bsc):  # noqa: F811
    second = as_("Admin", "POST", "/admin/programmes", json={"name": "BCom"}).json()
    maths = next(s["id"] for s in bsc["subject_list"] if s["name"] == "Maths")
    second = as_("Admin", "PUT", f"/admin/programmes/{second['id']}/subjects/{maths}").json()
    assert [s["name"] for s in second["subject_list"]] == ["Maths"]
    register(as_, bsc, "Maths", "Programming")
    register(as_, second, "Maths")
    as_("Admin", "DELETE", f"/admin/programmes/{bsc['id']}/people/{people['Student']}")
    assert [c["name"] for c in as_("Student", "GET", "/my-courses").json()] == ["Maths"]
    left = as_("Admin", "DELETE", f"/admin/programmes/{second['id']}/subjects/{maths}").json()
    assert left["subject_list"] == [] and as_("Admin", "GET", f"/admin/courses/{maths}").status_code == 200
    assert as_("Admin", "POST", "/admin/programmes", json={"name": "bcom"}).status_code == 409


def test_subjects_of_a_course_belong_to_the_college(as_, people, bsc):  # noqa: F811
    root("INSERT INTO app.study_subjects (institution_id, student_id, name) "
         "SELECT institution_id, id, 'maths' FROM app.users WHERE id = %s", (people["Student"],))
    register(as_, bsc, "Maths")
    subject, = as_("Student", "GET", "/subjects").json()         # the one they had is used
    assert subject["enrolled"] and subject["course"] is None    # and nothing is shared by itself
    url = f"/subjects/{subject['id']}"
    assert as_("Student", "DELETE", url).status_code == 409
    assert as_("Student", "PATCH", url, json={"name": "Mine"}).status_code == 409
    dated = as_("Student", "PATCH", url, json={"exam_date": "2030-01-01"})
    assert dated.status_code == 200 and dated.json()["exam_date"] == "2030-01-01"
    assert as_("Student", "POST", "/subjects", json={"name": "Own"}).status_code == 405


def test_names_follow_the_college_and_never_clash(as_, bsc):  # noqa: F811
    register(as_, bsc, "Programming")
    course = next(s for s in bsc["subject_list"] if s["name"] == "Programming")
    as_("Admin", "PUT", f"/admin/courses/{course['id']}", json={"code": "CS1", "name": "Python"})
    assert notes(as_) == [("Python", True)]
    again = as_("Admin", "POST", f"/admin/programmes/{bsc['id']}/subjects",
                json={"code": "CS1", "name": "Python", "term": "2028"})
    assert again.status_code == 201 and notes(as_) == [("Python", True), ("Python (CS1 2028)", True)]
