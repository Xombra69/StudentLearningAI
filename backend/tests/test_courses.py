"""Administrators set up courses, their people and their exams."""
import pytest

from tests.database import root
from tests.test_sign_in import NEW, add_user, as_, fake, people  # noqa: F401  (fixtures)

COURSE = {"code": "CS101", "name": "Programming", "term": "2026"}
EXAM = {"name": "Mid 1", "type": "written", "max_marks": 30, "exam_date": "2027-02-01"}


@pytest.fixture
def course(as_):  # noqa: F811
    made = as_("Admin", "POST", "/admin/courses", json=COURSE)
    assert made.status_code == 201, made.text
    return made.json()["id"]


def join(as_, course, *names):  # noqa: F811
    return as_("Admin", "POST", f"/admin/courses/{course}/people",
               json={"emails": [f"{n}@test.invalid" for n in names]})


def test_a_course_is_added_changed_and_removed(as_, course):  # noqa: F811
    url = f"/admin/courses/{course}"
    assert as_("Admin", "POST", "/admin/courses", json=COURSE).status_code == 409
    other = as_("Admin", "POST", "/admin/courses", json={**COURSE, "term": "2027"}).json()["id"]
    assert as_("Admin", "PUT", f"/admin/courses/{other}", json=COURSE).status_code == 409
    changed = as_("Admin", "PUT", url, json={**COURSE, "name": "Python"}).json()
    assert (changed["name"], changed["people"], changed["exams"]) == ("Python", [], [])
    assert len(as_("Admin", "GET", "/admin/courses").json()) == 2
    assert as_("Admin", "DELETE", url).status_code == 204
    assert as_("Admin", "GET", url).status_code == 404


def test_people_join_by_email(as_, course):  # noqa: F811
    done = join(as_, course, "STUDENT", "student", "teacher", "admin", "nobody", "outsider").json()
    assert {p["name"] for p in done["course"]["people"]} == {"Student", "Teacher"}
    assert (done["course"]["students"], done["course"]["faculty"]) == (1, 1)
    # Someone from another institution looks the same as nobody
    assert {p["email"]: p["message"] for p in done["problems"]} == {
        "admin@test.invalid": "Administrators do not join subjects.",
        "nobody@test.invalid": "There is no account with this address.",
        "outsider@test.invalid": "There is no account with this address."}
    assert join(as_, course, "student").json()["course"]["students"] == 1       # twice is fine


def test_leaving_a_course(as_, people, course):  # noqa: F811
    join(as_, course, "student", "teacher")
    url = f"/admin/courses/{course}"
    assert as_("Admin", "DELETE", url).status_code == 409
    left = as_("Admin", "DELETE", f"{url}/people/{people['Teacher']}").json()
    assert [p["name"] for p in left["people"]] == ["Student"]
    exam = as_("Admin", "POST", f"{url}/exams", json=EXAM).json()["exams"][0]["id"]
    root("INSERT INTO app.exam_marks (institution_id, exam_id, course_id, student_id, marks, "
         "entered_by) SELECT institution_id, %s, %s, id, 25, %s FROM app.users WHERE id = %s",
         (exam, course, people["Teacher"], people["Student"]))
    assert as_("Admin", "DELETE", f"{url}/people/{people['Student']}").status_code == 409
    # Marks also protect the exam
    assert as_("Admin", "DELETE", f"/admin/exams/{exam}").status_code == 409
    assert as_("Admin", "PUT", f"/admin/exams/{exam}", json={**EXAM, "max_marks": 20}).status_code == 409
    assert as_("Admin", "PUT", f"/admin/exams/{exam}", json={**EXAM, "max_marks": 25}).status_code == 200


def test_exams_and_maximum_marks(as_, course):  # noqa: F811
    url = f"/admin/courses/{course}/exams"
    exam = as_("Admin", "POST", url, json=EXAM).json()["exams"][0]
    assert {k: exam[k] for k in EXAM} == EXAM
    assert as_("Admin", "POST", url, json=EXAM).status_code == 409
    changed = as_("Admin", "PUT", f"/admin/exams/{exam['id']}",
                  json={"name": "Lab", "type": "Viva", "max_marks": 12.5}).json()["exams"][0]
    assert (changed["type"], changed["max_marks"], changed["exam_date"]) == ("Viva", 12.5, None)
    log = root("SELECT action FROM app.audit_logs WHERE record = 'exams' ORDER BY id")
    assert [r["action"] for r in log] == ["insert", "update"]
    assert as_("Admin", "DELETE", f"/admin/exams/{exam['id']}").json()["exams"] == []


@pytest.mark.parametrize("change", [{"max_marks": 0}, {"max_marks": 1001}, {"max_marks": 1.3},
                                    {"type": " "}, {"name": " "}])
def test_wrong_exam_details_are_refused(as_, course, change):  # noqa: F811
    assert as_("Admin", "POST", f"/admin/courses/{course}/exams",
               json={**EXAM, **change}).status_code == 422


def test_other_roles_and_institutions_reach_nothing(as_, course):  # noqa: F811
    exam = as_("Admin", "POST", f"/admin/courses/{course}/exams", json=EXAM).json()["exams"][0]["id"]
    url = f"/admin/courses/{course}"
    calls = [("GET", url, None), ("PUT", url, COURSE), ("DELETE", url, None),
             ("POST", url + "/people", {"emails": ["rival@test.invalid"]}),
             ("DELETE", url + "/people/1", None), ("POST", url + "/exams", EXAM),
             ("PUT", f"/admin/exams/{exam}", EXAM), ("DELETE", f"/admin/exams/{exam}", None)]
    for method, address, body in calls:
        for who, status in (("Student", 403), ("Teacher", 403), ("Rival", 404)):
            assert as_(who, method, address, json=body).status_code == status, (who, method, address)
    assert as_("Rival", "GET", "/admin/courses").json() == []
    assert as_("Admin", "GET", url).json()["exams"][0]["name"] == "Mid 1"


def test_details_of_people(as_, people):  # noqa: F811
    student = as_("Admin", "POST", "/admin/people",
                  json={**NEW, "roll_number": "21A1", "year": 2}).json()
    assert (student["programme"], student["year"], student["roll_number"]) == ("BSc", 2, "21A1")
    again = as_("Admin", "POST", "/admin/people",
                json={**NEW, "email": "ravi@test.invalid", "roll_number": "21A1"})
    assert again.status_code == 409 and "roll number" in again.json()["detail"]
    url = f"/admin/people/{student['id']}"
    changed = as_("Admin", "PATCH", url, json={"year": None, "roll_number": ""}).json()
    assert (changed["programme"], changed["year"], changed["roll_number"]) == ("BSc", None, None)
    assert as_("Admin", "PATCH", url, json={"department": "Physics"}).status_code == 409
    teacher = as_("Admin", "PATCH", f"/admin/people/{people['Teacher']}",
                  json={"department": "Physics"}).json()
    assert teacher["department"] == "Physics"
