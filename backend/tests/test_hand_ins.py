"""Students hand in assignments as photos, PDF or Word files, and faculty open them."""
import io
import zipfile

import pytest

from app import storage
from tests.database import root
from tests.test_courses import course, join  # noqa: F401  (fixtures)
from tests.test_sign_in import add_user, as_, fake, people  # noqa: F401
from tests.test_teaching import HOMEWORK, exam, hand_in  # noqa: F401

PHOTO = b"\xff\xd8\xff\xe0 a photo"


def word():
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as out:
        out.writestr("word/document.xml", "<w/>")
    return data.getvalue()


@pytest.fixture
def essay(as_, exam, course):  # noqa: F811
    made = as_("Teacher", "POST", f"/teaching/courses/{course}/assignments",
               json={**HOMEWORK, "due_at": "2099-01-10T18:00"})
    return made.json()["assignments"][0]["id"]


def send(as_, essay, *files, who="Student"):  # noqa: F811
    return as_(who, "POST", f"/assignments/{essay}/files",
               files=[("files", (name, data)) for name, data in files])


def mine(answer):
    return answer.json()[0]["assignments"][0]


def stored():
    return [f for f in storage.FILES_DIR.rglob("*") if f.is_file()]


def test_handing_in_and_opening_the_files(as_, people, essay):  # noqa: F811
    sent = send(as_, essay, ("page 1.jpeg", PHOTO), ("../my essay.docx", word()))
    assert sent.status_code == 200, sent.text
    assert [(f["name"], f["kind"]) for f in mine(sent)["files"]] == [
        ("page 1.jpg", "jpg"), ("my essay.docx", "docx")]
    assert mine(sent)["handed_in_at"] and not mine(sent)["published"]
    register = as_("Teacher", "GET", f"/teaching/assignments/{essay}/hand-ins").json()["students"]
    student = next(s for s in register if s["name"] == "Student")
    assert student["handed_in"] and student["handed_in_at"] and len(student["files"]) == 2
    assert all(s["files"] == [] for s in register if s["name"] != "Student")
    url = f"/hand-in-files/{student['files'][0]['id']}"
    for who in ("Student", "Teacher"):
        opened = as_(who, "GET", url)
        assert (opened.status_code, opened.content) == (200, PHOTO)
        assert opened.headers["content-type"] == "image/jpeg"
        assert opened.headers["x-content-type-options"] == "nosniff"
    for who in ("Second", "Colleague", "Admin", "Outsider"):
        assert as_(who, "GET", url).status_code == 404, who
    assert as_("Teacher", "GET", "/hand-in-files/nonsense").status_code == 404


def test_sending_again_replaces_until_it_is_marked(as_, people, essay):  # noqa: F811
    send(as_, essay, ("a.jpg", PHOTO), ("b.jpg", PHOTO))
    again = send(as_, essay, ("c.pdf", b"%PDF-1.7 text"))
    assert [f["name"] for f in mine(again)["files"]] == ["c.pdf"] and len(stored()) == 1
    # A record cannot say that work with files was not handed in
    for state in (False, None):
        assert hand_in(as_, essay, people["Student"], state).status_code == 409
    assert hand_in(as_, essay, people["Student"], True, marks=8).status_code == 200
    late = send(as_, essay, ("d.jpg", PHOTO))
    assert late.status_code == 409 and "already marked" in late.json()["detail"] and len(stored()) == 1


def test_nothing_after_the_deadline_or_from_outside(as_, essay):  # noqa: F811
    assert send(as_, essay, ("a.jpg", PHOTO), who="Outsider").status_code == 404
    assert send(as_, essay, ("a.jpg", PHOTO), who="Teacher").status_code == 403
    root("UPDATE app.assignments SET due_at = now() - interval '1 minute' WHERE id = %s", (essay,))
    closed = send(as_, essay, ("a.jpg", PHOTO))
    assert closed.status_code == 409 and "deadline" in closed.json()["detail"]
    assert stored() == [] and root("SELECT 1 FROM app.assignment_submissions") == []


@pytest.mark.parametrize("files, message", [
    ([("a.jpg", b"<script>")], "not a photo"), ([("a.docx", b"PK not a zip")], "not a photo"),
    ([("a.jpg", b"")], "not a photo"), ([("a.jpg", PHOTO)] * 11, "1 to 10 files"),
    ([("a.jpg", PHOTO + bytes(10 * 1024 * 1024))], "larger than 10 MB"),
    ([("a.jpg", PHOTO + bytes(9 * 1024 * 1024))] * 3, "25 MB")])
def test_wrong_files_are_refused(as_, essay, files, message):  # noqa: F811
    refused = send(as_, essay, *files)
    assert refused.status_code == 409 and message in refused.json()["detail"]
    assert stored() == []


def test_a_file_that_cannot_be_stored(as_, essay, monkeypatch):  # noqa: F811
    def broken(path, data):
        raise storage.StorageError("full")
    monkeypatch.setattr(storage, "save", broken)
    assert send(as_, essay, ("a.jpg", PHOTO)).status_code == 409
    assert root("SELECT 1 FROM app.assignment_submissions") == []


def test_notifications_open_the_assignment(as_, essay):  # noqa: F811
    links = {n["link"] for n in as_("Student", "GET", "/notifications").json()["items"]}
    assert f"/my-assignments?id={essay}" in links


# ---- The questions, from faculty ----

def post(as_, course, *files, who="Teacher", **more):  # noqa: F811
    return as_(who, "POST", f"/teaching/courses/{course}/assignments/upload",
               data={"title": "Sheet", "due_at": "2099-01-10T18:00", **more},
               files=[("files", (name, data)) for name, data in files] or None)


def test_faculty_post_questions_as_files(as_, exam, course):  # noqa: F811
    made = post(as_, course, ("sheet.docx", word()), ("figure.jpg", PHOTO), max_marks="10")
    assert made.status_code == 201, made.text
    sheet = made.json()["assignments"][0]
    assert ([f["name"] for f in sheet["question_files"]], sheet["max_marks"]) == (
        ["sheet.docx", "figure.jpg"], 10)
    seen = as_("Student", "GET", "/my-courses").json()[0]["assignments"][0]
    assert seen["question_files"] == sheet["question_files"] and seen["files"] == []
    url = f"/question-files/{seen['question_files'][1]['id']}"
    for who in ("Student", "Second", "Teacher"):
        assert as_(who, "GET", url).content == PHOTO
    for who in ("Colleague", "Admin", "Outsider"):
        assert as_(who, "GET", url).status_code == 404, who
    assert as_("Student", "GET", f"/hand-in-files/{url[-36:]}").status_code == 404


def test_questions_are_added_and_removed(as_, exam, course):  # noqa: F811
    sheet = post(as_, course).json()["assignments"][0]           # files are optional
    assert sheet["question_files"] == []
    url = f"/teaching/assignments/{sheet['id']}"

    def add(count, who="Teacher"):
        return as_(who, "POST", f"{url}/files", files=[("files", ("a.jpg", PHOTO))] * count)

    files = add(2).json()["assignments"][0]["question_files"]
    assert len(files) == 2 == len(stored())
    assert add(9).status_code == 409 and len(stored()) == 2
    assert add(1, "Colleague").status_code == 404
    gone = f"/teaching/question-files/{files[0]['id']}"
    assert as_("Colleague", "DELETE", gone).status_code == 404
    left = as_("Teacher", "DELETE", gone).json()["assignments"][0]["question_files"]
    assert left == files[1:] and len(stored()) == 1
    assert as_("Teacher", "DELETE", gone).status_code == 404
    assert as_("Teacher", "DELETE", url).status_code == 200 and stored() == []


def test_an_assignment_with_a_wrong_file_is_not_posted(as_, exam, course):  # noqa: F811
    assert post(as_, course, ("a.jpg", PHOTO), ("b.jpg", b"text")).status_code == 409
    assert post(as_, course, ("a.jpg", PHOTO), title=" ").status_code == 422
    assert post(as_, course, ("a.jpg", PHOTO), who="Colleague").status_code == 404
    assert stored() == [] == root("SELECT 1 FROM app.assignments")
    assert root("SELECT 1 FROM app.notifications WHERE unique_key LIKE %s", ("assignment:%",)) == []


# ---- Marking and more time ----

TICK = {"page": 0, "x": 0.5, "y": 0.25, "kind": "tick", "text": "", "points": []}
NOTE = {"page": 1, "x": 0.1, "y": 0.9, "kind": "note", "text": "Show the steps",
        "points": []}
LINE = {"page": 0, "x": 0.1, "y": 0.2, "kind": "pen", "text": "",
        "points": [[0.1, 0.2], [0.15, 0.3], [0.2, 0.2]]}


def grade(as_, essay, student, files, who="Teacher", **more):  # noqa: F811
    return as_(who, "PUT", f"/teaching/assignments/{essay}/students/{student}", json={
        "handed_in": True, "marks": 8, "feedback": "Good", "published": False,
        "files": [{"id": i, "annotations": a} for i, a in files.items()], **more})


def test_marks_on_a_file_are_seen_after_publishing(as_, people, essay):  # noqa: F811
    student = people["Student"]
    file = mine(send(as_, essay, ("a.jpg", PHOTO)))["files"][0]["id"]
    saved = grade(as_, essay, student, {file: [TICK, NOTE]})
    assert saved.status_code == 200, saved.text
    row = next(s for s in saved.json()["students"] if s["id"] == student)
    assert (row["marks"], row["feedback"], row["published"]) == (8, "Good", False)
    assert row["files"][0]["annotations"] == [TICK, NOTE]
    seen = mine(as_("Student", "GET", "/my-courses"))
    assert (seen["files"][0]["annotations"], seen["marks"], seen["published"]) == ([], None, False)
    grade(as_, essay, student, {file: [TICK]}, published=True)
    seen = mine(as_("Student", "GET", "/my-courses"))
    assert (seen["files"][0]["annotations"], seen["marks"], seen["published"]) == ([TICK], 8, True)
    grade(as_, essay, student, {file: [TICK]}, published=False)
    assert mine(as_("Student", "GET", "/my-courses"))["files"][0]["annotations"] == []


def test_lines_of_the_pen(as_, people, essay):  # noqa: F811
    file = mine(send(as_, essay, ("a.jpg", PHOTO)))["files"][0]["id"]
    longest = {**LINE, "points": [[0.1234, 0.5678]] * 500}
    saved = grade(as_, essay, people["Student"], {file: [LINE, TICK, longest]}, published=True)
    assert saved.status_code == 200, saved.text
    assert mine(as_("Student", "GET", "/my-courses"))["files"][0]["annotations"] == [LINE, TICK, longest]


def test_a_grade_is_saved_completely_or_not_at_all(as_, people, essay):  # noqa: F811
    student = people["Student"]
    file = mine(send(as_, essay, ("a.jpg", PHOTO)))["files"][0]["id"]
    for refused in (grade(as_, essay, student, {}), grade(as_, essay, student, {"x": []}),
                    grade(as_, essay, student, {file: [TICK]}, marks=11),
                    grade(as_, essay, student, {file: [TICK]}, handed_in=False, marks=None)):
        assert refused.status_code == 409, refused.text
    assert grade(as_, essay, student, {file: [TICK]}, who="Colleague").status_code == 404
    assert grade(as_, essay, student, {file: [TICK]}, who="Student").status_code == 403
    for wrong in ({"x": 1.1}, {"kind": "star"}, {"text": "a" * 301}, {"kind": "pen"},
                  {"points": [[0, 0]]}, {"points": LINE["points"]},
                  {"kind": "pen", "points": [[0, 0], [0, 1.1]]},
                  {"kind": "pen", "points": [[0, 0]] * 501}):
        assert grade(as_, essay, student, {file: [{**TICK, **wrong}]}).status_code == 422
    assert root("SELECT 1 FROM app.file_annotations") == []
    assert root("SELECT marks FROM app.assignment_submissions") == [{"marks": None}]
    # Replaced while the teacher was looking at the first file
    send(as_, essay, ("b.jpg", PHOTO))
    late = grade(as_, essay, student, {file: [TICK]})
    assert late.status_code == 409 and "other files" in late.json()["detail"]
    # Work on paper has no files
    root("DELETE FROM app.submission_files")
    assert grade(as_, essay, student, {}, published=True).status_code == 200


def test_more_time(as_, people, essay):  # noqa: F811
    url = f"/teaching/assignments/{essay}/extend"

    def extend(due, who="Teacher"):
        return as_(who, "POST", url, json={"due_at": due})

    root("UPDATE app.assignments SET due_at = now() - interval '1 day' WHERE id = %s", (essay,))
    assert send(as_, essay, ("a.jpg", PHOTO)).status_code == 409
    assert extend("2020-01-01T10:00").status_code == 409
    assert extend("2098-01-01T10:00", "Colleague").status_code == 404
    made = extend("2098-01-01T10:00")
    assert made.json()["assignments"][0]["due_at"].startswith("2098-01-01T10:00")
    assert extend("2097-01-01T10:00").status_code == 409        # never earlier
    news = [n for n in as_("Student", "GET", "/notifications").json()["items"]
            if n["title"] == "More time: Essay"]
    assert [(n["body"], n["link"]) for n in news] == [
        ("CS101 · now due 1 Jan, 10:00", f"/my-assignments?id={essay}")]
    assert send(as_, essay, ("a.jpg", PHOTO)).status_code == 200
