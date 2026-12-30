"""Private study data disappears 90 days after an account is switched off, and nothing else does."""
import pytest

from app import storage
from app.database import db
from app.rag import library
from app.services import departed, quizzes
from tests.database import root
from tests.test_class_quizzes import hand_in as answer
from tests.test_class_quizzes import quiz, teach  # noqa: F401  (fixtures)
from tests.test_courses import EXAM, course, join  # noqa: F401
from tests.test_sign_in import add_user, as_, fake, people  # noqa: F401
from tests.test_teaching import mark

QUESTION = [{"question": "Q", "options": ["a", "b"], "answer": "a", "explanation": ""}]
PRIVATE = ("study_subjects", "documents", "document_chunks", "tasks", "notes", "chat_messages",
           "asked_questions", "jobs", "notifications", "device_tokens")


def study(student):
    subject = db.add_subject(student, "Maths")
    assert library.add_file(student, subject, "a.txt", b"Trees are graphs")[0]
    db.save_note(student, "N", "C")
    root("INSERT INTO app.tasks (institution_id, student_id, title, deadline, minutes) "
         "SELECT institution_id, id, 'T', '2030-01-01', 30 FROM app.users WHERE id = %s", (student,))
    root("INSERT INTO app.chat_messages (institution_id, student_id, role, message) "
         "SELECT institution_id, id, 'user', 'Hi' FROM app.users WHERE id = %s", (student,))
    root("INSERT INTO app.device_tokens (institution_id, user_id, token) "
         "SELECT institution_id, id, 'device-' || id FROM app.users WHERE id = %s", (student,))
    practice = quizzes.store(student, "Loops", 1, QUESTION)
    quizzes.submit(student, practice, ["a"])


def left(student):
    """How many private records and files the student still has."""
    count = sum(root(f"SELECT count(*) AS n FROM app.{t} WHERE "
                     f"{'user_id' if t in ('jobs', 'notifications', 'device_tokens') else 'student_id'}"
                     " = %s", (student,))[0]["n"] for t in PRIVATE)
    count += root("SELECT count(*) AS n FROM app.quizzes WHERE owner_id = %s", (student,))[0]["n"]
    return count, len([f for f in (storage.FILES_DIR / str(student)).glob("*")])


def off_since(student, days):
    root("UPDATE app.users SET deactivated_at = now() - make_interval(days => %s) WHERE id = %s",
         (days, student))


def switch(as_, student, active):  # noqa: F811
    changed = as_("Admin", "PATCH", f"/admin/people/{student}", json={"active": active})
    assert changed.status_code == 200, changed.text
    return changed.json()


@pytest.fixture
def student(as_, people, fake):  # noqa: F811
    for name in people:
        fake.accounts[name] = {"email": f"{name.lower()}@test.invalid", "disabled": False}
    study(people["Student"])
    return people["Student"]


def test_deleted_after_90_days_and_not_before(as_, people, student):  # noqa: F811
    before = left(student)
    assert before == (8, 1)
    assert switch(as_, student, False)["erase_on"]
    off_since(student, 89)
    assert departed.erase_due() == 0 and left(student) == before
    off_since(student, 91)
    assert departed.erase_due() == 1 and left(student) == (0, 0)
    assert departed.erase_due() == 0
    person = next(p for p in as_("Admin", "GET", "/admin/people").json() if p["id"] == student)
    assert person["erase_on"] is None and person["erased_on"]
    log = as_("Admin", "GET", "/admin/activity").json()["entries"][0]
    assert (log["actor"], log["changes"]) == (None, ["Private study data deleted, 90 days after leaving"])


def test_official_records_stay(as_, student, course, quiz, teach):  # noqa: F811
    exam = as_("Admin", "POST", f"/admin/courses/{course}/exams", json=EXAM).json()["exams"][0]["id"]
    mark(as_, exam, (student, 24))
    teach("open")
    assert answer(as_, quiz, "a", "b").status_code == 200
    switch(as_, student, False)
    off_since(student, 91)
    assert departed.erase_due() == 1 and left(student) == (0, 0)
    # Every table that names a student, also ones added later
    columns = root("SELECT table_name AS t, column_name AS c FROM information_schema.columns "
                   "JOIN pg_tables ON tablename = table_name AND schemaname = table_schema "
                   "WHERE table_schema = 'app' AND column_name IN ('student_id', 'user_id', 'owner_id')")
    kept = {r["t"]: n for r in columns if (n := root(
        f"SELECT count(*) AS n FROM app.{r['t']} WHERE {r['c']} = %s", (student,))[0]["n"])}
    assert kept == {"student_profiles": 1, "enrolments": 1, "exam_marks": 1, "quiz_attempts": 1,
                    "attempt_answers": 2}


def test_only_departed_students(as_, people, student):  # noqa: F811
    before = left(student)
    off_since(student, 500)                                     # active: the date does not matter
    assert root("SELECT deactivated_at FROM app.users WHERE id = %s", (student,))[0] == {
        "deactivated_at": None}
    switch(as_, student, False)
    off_since(student, 91)
    assert switch(as_, student, True)["erase_on"] is None       # back in time
    assert departed.erase_due() == 0 and left(student) == before
    switch(as_, student, False)                                 # the 90 days start again
    assert departed.erase_due() == 0 and left(student) == before
    switch(as_, people["Teacher"], False)
    off_since(people["Teacher"], 91)
    assert departed.erase_due() == 0


def test_a_failure_is_tried_again_and_stops_nobody_else(as_, fake, student, monkeypatch):  # noqa: F811
    other = add_user("Second", "student")
    fake.accounts["Second"] = {"email": "second@test.invalid", "disabled": False}
    study(other)
    before = left(student)
    for who in (student, other):
        switch(as_, who, False)
        off_since(who, 91)
    real = storage.delete

    def shaky(path):
        if path.startswith(f"{student}/"):
            raise storage.StorageError("File storage refused DELETE: status 503")
        real(path)
    monkeypatch.setattr(storage, "delete", shaky)
    assert departed.erase_due() == 1
    assert (left(student), left(other)) == (before, (0, 0))
    monkeypatch.setattr(storage, "delete", real)
    assert departed.erase_due() == 1 and left(student) == (0, 0)
