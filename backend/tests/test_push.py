"""Push messages and timed reminders, with a pretend Firebase."""
import httpx
import pytest

from app import firebase
from app.services import push
from tests.database import root
from tests.test_courses import course, join  # noqa: F401  (fixtures)
from tests.test_notifications import news
from tests.test_sign_in import add_user, as_, fake, people  # noqa: F401
from tests.test_teaching import HOMEWORK, exam, homework, mark  # noqa: F401

PHONE, LAPTOP = "phone-installation-01", "laptop-installation-1"
REAL_PUSH = firebase.push
DAY = "2030-01-10"
EVENING = DAY + "T18:00+05:30"


@pytest.fixture
def phone(monkeypatch):
    """Remembers what was sent. Devices in phone.dead no longer exist."""
    class Phone:
        sent, dead = [], set()

        def push(self, device, data, wait=0):
            if device in self.dead:
                raise firebase.DeadDevice
            self.sent.append((device, data["title"], data["link"]))
    phone = Phone()
    phone.sent, phone.dead = [], set()
    monkeypatch.setattr(firebase, "push", phone.push)
    return phone


def device(as_, method="PUT", who="Student", name=PHONE, url="/devices"):  # noqa: F811
    return as_(who, method, url, json={"id": name}).status_code


def devices():
    return {r["token"]: r["name"] for r in root(
        "SELECT d.token, u.name FROM app.device_tokens d JOIN app.users u ON u.id = d.user_id")}


def publish(as_, exam, published=True):  # noqa: F811
    as_("Teacher", "POST", f"/teaching/exams/{exam}/publish", json={"published": published})


def test_news_reaches_every_device_once(as_, people, exam, phone):  # noqa: F811
    assert device(as_) == device(as_) == device(as_, name=LAPTOP) == 204
    second = root("SELECT id FROM app.users WHERE name = 'Second'")[0]["id"]
    mark(as_, exam, (people["Student"], 25), (second, 9))       # Second has no device
    publish(as_, exam)
    push.send_waiting()
    assert sorted(phone.sent) == [(d, "Your result is available: Mid 1", "/marks")
                                  for d in (LAPTOP, PHONE)]
    assert push.send_waiting() == 0


def test_dead_devices_are_forgotten(as_, people, exam, phone):  # noqa: F811
    device(as_)
    device(as_, name=LAPTOP)
    phone.dead.add(PHONE)
    mark(as_, exam, (people["Student"], 25))
    publish(as_, exam)
    push.send_waiting()
    assert (len(phone.sent), devices()) == (1, {LAPTOP: "Student"})


def test_a_short_interruption_loses_nothing(as_, people, exam, monkeypatch):  # noqa: F811
    device(as_)
    mark(as_, exam, (people["Student"], 25))
    monkeypatch.setattr(push, "RETRY_AFTER", (0, 0))
    for failures, sent in ((2, 1), (3, 0)):
        tries = []

        def shaky(*args):
            tries.append(1)
            if len(tries) <= failures:
                raise firebase.FirebaseError("ConnectError")
        monkeypatch.setattr(firebase, "push", shaky)
        publish(as_, exam, False)
        publish(as_, exam)
        assert (push.send_waiting(), len(tries)) == (sent, 3)


def test_what_was_seen_or_is_old_is_not_sent(as_, people, exam, phone):  # noqa: F811
    device(as_)
    mark(as_, exam, (people["Student"], 25))
    publish(as_, exam)
    as_("Student", "POST", "/notifications/read", json={"up_to": news(as_)["items"][0]["id"]})
    assert push.send_waiting() == 0
    publish(as_, exam, False)
    publish(as_, exam)
    root("UPDATE app.notifications SET created_at = now() - interval '7 hours'")
    assert push.send_waiting() == 0
    root("UPDATE app.notifications SET created_at = now()")
    root("UPDATE app.users SET active = false WHERE id = %s", (people["Student"],))
    assert push.send_waiting() == 0
    root("UPDATE app.users SET active = true WHERE id = %s", (people["Student"],))
    assert push.send_waiting() == 1


def test_a_browser_belongs_to_the_last_person(as_, people, exam, phone):  # noqa: F811
    device(as_)
    assert device(as_, "DELETE", "Second") == 204               # not theirs, so it stays
    assert devices() == {PHONE: "Student"}
    device(as_, who="Second")
    assert devices() == {PHONE: "Second"}
    assert device(as_, "POST", url="/devices/test") == 404
    assert device(as_, "POST", "Second", url="/devices/test") == 204
    assert phone.sent[0][:2] == (PHONE, "It works")
    assert device(as_, "DELETE", "Second") == 204
    assert devices() == {}
    assert device(as_, who="Teacher") == 403
    assert device(as_, name="short") == device(as_, name="x" * 12 + "'; --") == 422
    for n in range(12):
        device(as_, name=f"installation-{n:02}")
    assert len(devices()) == 10 and "installation-00" not in devices()


def remind(moment):
    root("DELETE FROM app.notifications")
    for _ in range(2):              # twice, because it runs every five minutes
        root("SELECT app.make_reminders(%s)", (moment,))
    return sorted((r["name"], r["title"], r["body"]) for r in root(
        "SELECT u.name, n.title, n.body FROM app.notifications n JOIN app.users u ON u.id = n.user_id"))


def study(student, start, status="planned"):
    task = root("INSERT INTO app.tasks (institution_id, student_id, title, deadline, minutes) SELECT "
                "institution_id, id, 'T', '2030-02-01', 30 FROM app.users WHERE id = %s RETURNING id",
                (student,))[0]["id"]
    root("INSERT INTO app.study_sessions (institution_id, student_id, task_id, starts_at, minutes, "
         "status) SELECT institution_id, id, %s, %s, 25, %s FROM app.users WHERE id = %s",
         (task, f"{DAY}T{start}+05:30", status, student))


def test_study_sessions(as_, people, phone):  # noqa: F811
    for start in ("10:00", "10:30", "11:00", "14:00"):
        study(people["Student"], start)
    study(people["Student"], "20:00", "done")
    assert remind(DAY + "T09:50+05:30") == []                   # no device
    device(as_)
    expected = [("Student", "Study session at 10:00", "")]
    assert remind(DAY + "T09:50+05:30") == expected
    assert news(as_)["unread"] == 0                             # the website has its own reminder
    assert push.send_waiting() == 1
    assert remind(DAY + "T09:40+05:30") == remind(DAY + "T10:20+05:30") == []
    assert remind(DAY + "T13:45+05:30") == [("Student", "Study session at 14:00", "")]
    assert remind(DAY + "T19:50+05:30") == []


def test_what_is_due_tomorrow(as_, people, course, exam, phone):  # noqa: F811
    device(as_)
    as_("Admin", "PUT", f"/admin/exams/{exam}", json={
        "name": "Mid 1", "type": "written", "max_marks": 30, "exam_date": "2030-01-11"})
    made = as_("Teacher", "POST", f"/teaching/courses/{course}/assignments",
               json={**HOMEWORK, "due_at": "2030-01-11T00:30"}).json()["assignments"]
    as_("Teacher", "PUT", f"/teaching/assignments/{made[0]['id']}/hand-ins", json={
        "entries": [{"student_id": people["Student"], "handed_in": True}]})
    for day in ("2030-01-11", "2030-01-11", "2030-01-12"):
        root("INSERT INTO app.tasks (institution_id, student_id, title, deadline, minutes) SELECT "
             "institution_id, id, 'Private title', %s, 30 FROM app.users WHERE id = %s",
             (day, people["Student"]))
    root("INSERT INTO app.study_subjects (institution_id, student_id, name, exam_date) SELECT "
         "institution_id, id, 'DBMS', '2030-01-11' FROM app.users WHERE id = %s", (people["Student"],))
    assert remind(EVENING) == [
        ("Second", "Assignment due tomorrow: Essay", "CS101 · due 11 Jan, 00:30"),
        ("Second", "Exam tomorrow: Mid 1", "CS101"),
        ("Student", "2 tasks are due tomorrow", ""), ("Student", "Exam tomorrow: DBMS", ""),
        ("Student", "Exam tomorrow: Mid 1", "CS101")]
    for quiet in ("T16:59+05:30", "T22:00+05:30"):
        assert remind(DAY + quiet) == []


@pytest.mark.parametrize("status, text, error", [
    (200, "{}", None), (404, "{}", firebase.DeadDevice),
    (403, '{"errorCode": "SENDER_ID_MISMATCH"}', firebase.DeadDevice),
    (403, "{}", firebase.FirebaseError), (400, "{}", firebase.FirebaseError),
    (503, "{}", firebase.FirebaseError)])
def test_answers_from_firebase(monkeypatch, status, text, error):
    asked = []

    def post(url, **kwargs):
        asked.append((url, kwargs["json"]["message"]))
        return httpx.Response(status, text=text)
    monkeypatch.setattr(firebase, "_access_token", lambda: "t")
    monkeypatch.setattr(httpx, "post", post)
    if error:
        with pytest.raises(error):
            REAL_PUSH(PHONE, {"title": "x"})
    else:
        REAL_PUSH(PHONE, {"title": "x"})
    assert asked[0][0].endswith("/v1/projects/test-project/messages:send")
    assert (asked[0][1]["fid"], asked[0][1]["data"]) == (PHONE, {"title": "x"})
