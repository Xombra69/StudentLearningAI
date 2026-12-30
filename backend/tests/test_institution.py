"""Administrators see totals that match the records, and who changed what."""
import pytest

from tests.database import root
from tests.test_courses import EXAM, course, join  # noqa: F401  (fixtures)
from tests.test_sign_in import add_user, as_, fake, people  # noqa: F401
from tests.test_teaching import exam, hand_in, homework, mark  # noqa: F401

CLASS = ["Student", "Second", "Third", "Fourth", "Fifth"]
NOTHING = {"exams": None, "assignments": None, "quizzes": None, "support": None}


@pytest.fixture
def ids(as_, people, course, exam):  # noqa: F811
    """Five students in the course, by name."""
    for name in CLASS[2:]:
        add_user(name, "student")
    join(as_, course, *(n.lower() for n in CLASS))
    return {r["name"]: r["id"] for r in root("SELECT id, name FROM app.users")}


def overview(as_, who="Admin"):  # noqa: F811
    answer = as_(who, "GET", "/admin/overview")
    assert answer.status_code == 200, answer.text
    return answer.json()


def totals(row):
    return {k: row[k] for k in NOTHING}


def test_totals_match_the_records(as_, ids, course, exam, homework):  # noqa: F811
    as_("Admin", "PATCH", f"/admin/people/{ids['Teacher']}", json={"department": "Physics"})
    mark(as_, exam, *zip([ids[n] for n in CLASS], [30, 24, 15, 9, 6]))
    hand_in(as_, homework, ids["Student"], True, marks=9)       # one result stays hidden
    quiz = root("INSERT INTO app.quizzes (institution_id, kind, owner_id, course_id, topic, asked, "
                "status) SELECT institution_id, 'class', id, %s, 'Q', 4, 'closed' FROM app.users "
                "WHERE id = %s RETURNING id", (course, ids["Teacher"]))[0]["id"]
    for name, score in zip(CLASS, [4, 3, 2, 1, 1]):
        root("INSERT INTO app.quiz_attempts (institution_id, quiz_id, student_id, score, total) "
             "SELECT institution_id, %s, id, %s, 4 FROM app.users WHERE id = %s",
             (quiz, score, ids[name]))
    seen = overview(as_)
    expected = {"exams": 56.0, "assignments": None, "quizzes": 55.0, "support": 2}
    assert totals(seen["courses"][0]) == totals(seen["totals"]) == expected
    assert [(d["name"], d["courses"], d["students"], totals(d)) for d in seen["departments"]] == [
        ("Physics", 1, 5, expected)]
    assert (seen["students"], seen["courses"][0]["students"]) == (5, 5)
    # The same people as on the faculty's own list
    listed = as_("Teacher", "GET", f"/teaching/courses/{course}").json()["support"]
    assert {s["name"] for s in listed} == {"Fourth", "Fifth"}


def test_small_groups_are_hidden_and_not_in_any_total(as_, ids, course, exam):  # noqa: F811
    mark(as_, exam, *((ids[n], 15) for n in CLASS[:4]))
    mark(as_, exam, (ids["Fifth"], "absent"))                   # absent is not a result
    seen = overview(as_)
    assert totals(seen["courses"][0]) == totals(seen["totals"]) == {**NOTHING, "support": 0}
    mark(as_, exam, (ids["Fifth"], 15))
    assert overview(as_)["totals"]["exams"] == 50.0

    small = as_("Admin", "POST", "/admin/courses", json={"code": "PH1", "name": "Optics"}).json()["id"]
    join(as_, small, "student", "teacher")
    other = as_("Admin", "POST", f"/admin/courses/{small}/exams", json=EXAM).json()["exams"][0]["id"]
    mark(as_, other, (ids["Student"], 0))
    seen = overview(as_)
    # The low mark would show in a total that moved
    assert (seen["totals"]["exams"], seen["totals"]["support"]) == (50.0, 0)
    assert totals(next(c for c in seen["courses"] if c["id"] == small)) == NOTHING
    assert [(d["name"], d["courses"], d["students"], d["exams"]) for d in seen["departments"]] == [
        ("No department", 2, 5, 50.0)]


def test_a_course_counts_in_each_department_once(as_, ids, course, exam):  # noqa: F811
    for who, department in (("Teacher", "Physics"), ("Colleague", "Maths")):
        as_("Admin", "PATCH", f"/admin/people/{ids[who]}", json={"department": department})
    add_user("Helper", "faculty")
    helper = root("SELECT id FROM app.users WHERE name = 'Helper'")[0]["id"]
    as_("Admin", "PATCH", f"/admin/people/{helper}", json={"department": "physics"})
    join(as_, course, "colleague", "helper")
    assert [(d["name"].lower(), d["courses"], d["students"]) for d in overview(as_)["departments"]] == [
        ("maths", 1, 5), ("physics", 1, 5)]


def studied(student, minutes, days_ago=1):
    task = root("INSERT INTO app.tasks (institution_id, student_id, title, deadline, minutes) SELECT "
                "institution_id, id, 'T', '2030-01-01', 30 FROM app.users WHERE id = %s RETURNING id",
                (student,))[0]["id"]
    root("INSERT INTO app.study_sessions (institution_id, student_id, task_id, starts_at, minutes, "
         "status, completed_at) SELECT institution_id, id, %s, now(), %s, 'done', "
         "now() - make_interval(days => %s) FROM app.users WHERE id = %s",
         (task, minutes, days_ago, student))


def test_private_study_is_only_a_total(as_, ids):  # noqa: F811
    for name in CLASS[:4]:
        studied(ids[name], 25)
        studied(ids[name], 25)
    studied(ids["Fifth"], 50, days_ago=8)
    studied(ids["Outsider"], 50)
    assert overview(as_)["study"] is None
    studied(ids["Fifth"], 30)
    assert overview(as_)["study"] == {"students": 5, "minutes": 230, "quizzes": 0}
    assert overview(as_, "Rival")["study"] is None


def log(as_, who="Admin", **params):  # noqa: F811
    answer = as_(who, "GET", "/admin/activity", params=params)
    assert answer.status_code == 200, answer.text
    return answer.json()["entries"]


def test_the_log_tells_who_changed_which_marks(as_, ids, exam, homework):  # noqa: F811
    student = ids["Student"]
    root("UPDATE app.student_profiles SET roll_number = '21A1' WHERE user_id = %s", (student,))
    mark(as_, exam, (student, 24.5))
    as_("Teacher", "POST", f"/teaching/exams/{exam}/publish", json={"published": True})
    mark(as_, exam, (student, 26))
    mark(as_, exam, (student, "absent"))
    mark(as_, exam, (student, None))
    entries = log(as_, show="marks")
    assert {(e["actor"], e["about"]) for e in entries} == {("Teacher", "Student (21A1) · Mid 1 · CS101")}
    assert [e["changes"] for e in entries] == [
        ["Marks removed: absent"], ["Marks changed: 26 → absent"], ["Marks changed: 24.5 → 26"],
        ["Shown to the student"], ["Marks entered: 24.5"]]
    assert [e["changes"] for e in log(as_, show="corrections")] == [e["changes"] for e in entries[:3]]

    hand_in(as_, homework, student, False)
    hand_in(as_, homework, student, True, marks=8, feedback="A private word")
    hand_in(as_, homework, student, True, marks=7, feedback="A private word")
    entries = log(as_, search="essay")
    assert [e["changes"] for e in entries] == [
        ["Marks changed: 8 → 7"], ["Handed in", "Marks changed: nothing → 8", "Feedback changed"],
        ["Recorded: not handed in"]]
    assert "private word" not in str(entries)
    assert len(log(as_, show="corrections")) == 4               # first marks are no correction


def test_the_log_shows_accounts_and_exams(as_, people, course):  # noqa: F811
    new = {"name": "Asha", "email": "asha@test.invalid", "role": "student"}
    person = as_("Admin", "POST", "/admin/people", json=new).json()["id"]
    as_("Admin", "PATCH", f"/admin/people/{person}", json={"name": "Asha K", "active": False})
    entries = log(as_, search="asha")
    assert [(e["actor"], e["changes"]) for e in entries] == [
        ("Admin", ["Name changed: Asha → Asha K", "Account switched off"]),
        ("Admin", ["Account added: student"])]
    assert "uid" not in str(entries)

    made = as_("Admin", "POST", f"/admin/courses/{course}/exams", json=EXAM).json()["exams"][0]["id"]
    as_("Admin", "PUT", f"/admin/exams/{made}", json={**EXAM, "max_marks": 40, "exam_date": None})
    as_("Admin", "DELETE", f"/admin/exams/{made}")
    assert [(e["about"], e["changes"]) for e in log(as_, show="exams")] == [
        ("Mid 1 · CS101", ["Exam deleted, maximum marks 40"]),
        ("Mid 1 · CS101", ["Date changed: 2027-02-01 → nothing", "Maximum marks changed: 30 → 40"]),
        ("Mid 1 · CS101", ["Exam added, maximum marks 30"])]


def test_the_log_comes_in_parts_and_can_be_searched(as_, ids, exam):  # noqa: F811
    for n in range(60):
        mark(as_, exam, (ids["Student"], n % 30))
    first = as_("Admin", "GET", "/admin/activity", params={"show": "marks"}).json()
    rest = as_("Admin", "GET", "/admin/activity",
               params={"show": "marks", "before": first["entries"][-1]["id"]}).json()
    assert (len(first["entries"]), first["more"]) == (50, True)
    assert (len(rest["entries"]), rest["more"]) == (10, False)
    assert len({e["id"] for e in first["entries"] + rest["entries"]}) == 60
    assert len(log(as_, show="marks", search="MID stud teach")) == 50
    for nothing in ("nobody", "%", "_", "\\"):
        assert log(as_, search=nothing) == []
    for wrong in ({"show": "x"}, {"before": 0}, {"search": "\0"}, {"search": "x" * 101}):
        assert as_("Admin", "GET", "/admin/activity", params=wrong).status_code == 422


def test_only_administrators_of_the_institution(as_, ids, exam):  # noqa: F811
    mark(as_, exam, *((ids[n], 15) for n in CLASS))
    for url in ("/admin/overview", "/admin/activity"):
        for who in ("Student", "Teacher"):
            assert as_(who, "GET", url).status_code == 403
    rival = overview(as_, "Rival")
    assert (rival["courses"], rival["departments"], totals(rival["totals"])) == ([], [], NOTHING)
    assert log(as_, "Rival", show="marks") == []
    assert "Student" not in str(log(as_, "Rival"))
