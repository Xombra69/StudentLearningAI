"""One student can never see or change another's data, and errors reveal nothing."""
import pytest

from app import config
from app.core import identity
from app.database import db
from app.services import progress

FAR = "2090-01-01"
PLAN = {"topics": ["A"], "exam_date": FAR}


@pytest.fixture
def victim(sid):
    """Another student with one of everything."""
    other = db.add_student("Other", "BSc")
    subject = db.add_subject(other, "Private subject")
    task = db.add_task(other, "Private task", FAR, 100, subject)
    db.replace_planned_for(other, [task], [
        {"task_id": task, "minutes": 25, "topic": "T", "start_time": "2089-01-01T18:00"}])
    db.save_note(other, "Private note", "text")
    return {"student": other, "subject": subject, "task": task,
            "session": db.get_sessions(other)[0]["id"], "note": db.get_notes(other)[0]["id"]}


def everything(student):
    return (db.get_student(student), db.list_subjects(student), db.get_all_tasks(student),
            db.get_sessions(student), db.get_notes(student))


@pytest.mark.parametrize("method, url, body", [
    ("GET", "/subjects/{subject}", None),
    ("PATCH", "/subjects/{subject}", {"name": "Stolen"}),
    ("PATCH", "/subjects/{subject}", {"exam_date": None}),
    ("POST", "/subjects/{subject}/plan", PLAN),
    ("POST", "/tasks/{task}/done", None),
    ("POST", "/sessions/{session}/done", None),
    ("PUT", "/schedule", {"task_ids": ["{task}"]}),
    ("POST", "/tasks", {"title": "T", "deadline": FAR, "subject_id": "{subject}"}),
    ("GET", "/progress?subject_id={subject}", None)])
def test_other_students_records_look_like_they_do_not_exist(api, victim, method, url, body):
    def fill(value):
        if isinstance(value, str) and value.startswith("{"):
            return int(value.format(**victim))
        return [fill(v) for v in value] if isinstance(value, list) else value

    before = everything(victim["student"])
    body = {k: fill(v) for k, v in body.items()} if body else None
    response = api.request(method, url.format(**victim), json=body)
    assert response.status_code == 404
    assert "Private" not in response.text
    assert everything(victim["student"]) == before


def test_lists_only_show_your_own(api, victim):
    for url in ("/me", "/today", "/subjects", "/tasks", "/sessions", "/progress"):
        response = api.get(url)
        assert response.status_code == 200
        assert "Private" not in response.text and "Other" not in response.text


def test_database_refuses_changes_to_other_students_records(sid, victim):
    before = everything(victim["student"])
    assert not db.complete_session(sid, victim["session"])
    assert not db.complete_task(sid, victim["task"])
    assert not db.delete_note(sid, victim["note"])
    assert not db.rename_subject(sid, victim["subject"], "Stolen")
    assert not db.delete_subject(sid, victim["subject"])
    assert not db.set_exam_date(sid, victim["subject"], FAR)
    assert not db.set_task_topics(sid, victim["task"], "[]")
    assert everything(victim["student"]) == before


@pytest.mark.parametrize("student", [None, "", "0", "999", "-1", "1 OR 1=1", "²", "9" * 40])
def test_unknown_students_are_refused(server, sid, student):
    headers = {} if student is None else {"X-Test-Student": student.encode("utf-8")}
    for url in ("/me", "/today", "/subjects", "/tasks", "/sessions", "/progress"):
        assert server.get(url, headers=headers).status_code == 401


def test_every_request_except_health_needs_a_student(server):
    paths = server.get("/openapi.json").json()["paths"]
    assert len(paths) >= 12
    for path, methods in paths.items():
        for method in methods:
            response = server.request(method, path.replace("{", "").replace("}", ""))
            assert response.status_code == (200 if path == "/health" else 401), (method, path)


def test_unexpected_errors_reveal_nothing(api, monkeypatch):
    def crash(*args):
        raise ValueError("secret path C:/private")

    monkeypatch.setattr(progress, "today_stats", crash)
    response = api.get("/today")
    assert response.status_code == 500
    assert response.json() == {"detail": "Something went wrong. Try again."}


def test_only_our_website_may_call_from_a_browser(api):
    good = api.get("/me", headers={"Origin": "http://localhost:3000"})
    assert good.headers["access-control-allow-origin"] == "http://localhost:3000"
    bad = api.get("/me", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in bad.headers
    assert api.get("/me", headers={"Host": "evil.example"}).status_code == 400


def test_refuses_to_start_on_a_server(monkeypatch):
    for name in identity.HOST_MARKERS:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(config, "APP_ENV", "local")
    identity.check_safe_to_start()
    monkeypatch.setenv("RENDER", "true")
    with pytest.raises(RuntimeError, match="looks like a server"):
        identity.check_safe_to_start()
    monkeypatch.delenv("RENDER")
    for value in ("", "production", "Local"):
        monkeypatch.setattr(config, "APP_ENV", value)
        with pytest.raises(RuntimeError, match="no real sign-in"):
            identity.check_safe_to_start()
