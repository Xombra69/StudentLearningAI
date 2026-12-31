from datetime import datetime, timedelta

import pytest

from app.agents import topic_planner
from app.database import db
from app.utils import clock

NOW = datetime(2030, 1, 5, 17, 0)


@pytest.fixture(autouse=True)
def fixed_time(monkeypatch):
    monkeypatch.setattr(clock, "now", lambda: NOW)
    monkeypatch.setattr(clock, "today", NOW.date)
    monkeypatch.setattr(topic_planner, "topics_for",
                        lambda title, count, student_id, subject_id=None: [
                            f"{title} {n}" for n in range(1, count + 1)])


def day(days):
    return (NOW.date() + timedelta(days=days)).isoformat()


def ok(response, status=200):
    assert response.status_code == status, response.text
    return response.json() if response.content else None


def test_health_needs_no_student(server):
    assert ok(server.get("/health")) == {"status": "ok", "database": "ok"}


def test_the_notice_is_read_once(api, sid):
    assert api.get("/me").json()["notice_seen"] is False
    assert api.patch("/me", json={"avatar": "owl"}).json()["notice_seen"] is False
    for _ in range(2):
        assert api.patch("/me", json={"notice_seen": True}).json()["notice_seen"] is True
    assert api.get("/me").json()["notice_seen"] is True
    assert api.patch("/me", json={"notice_seen": False}).status_code == 422


def test_profile(api, sid):
    assert ok(api.get("/me")) == {"id": sid, "name": "Test", "course": "BSc",
                                  "avatar": "fox", "daily_limit": 120, "notice_seen": False}
    changed = ok(api.patch("/me", json={"daily_limit": 90, "avatar": "owl"}))
    assert (changed["daily_limit"], changed["avatar"]) == (90, "owl")
    for bad in ({"daily_limit": 5}, {"daily_limit": 999}, {"avatar": "dragon"}, {"id": 2}):
        ok(api.patch("/me", json=bad), 422)
    assert ok(api.get("/me")) == changed


def test_subjects(api):
    assert ok(api.get("/subjects")) == []
    graphs = ok(api.post("/subjects", json={"name": "  Graphs "}), 201)
    assert (graphs["name"], graphs["exam"]["state"], graphs["topics"]) == ("Graphs", "none", [])
    url = f"/subjects/{graphs['id']}"
    assert ok(api.post("/subjects", json={"name": "graphs"}), 409) == {
        "detail": "You already have a subject called graphs."}
    ok(api.post("/subjects", json={"name": "   "}), 422)

    dated = ok(api.patch(url, json={"exam_date": day(10)}))
    assert dated["exam"] == {"state": "ahead", "days": 10, "urgency": "medium"}
    renamed = ok(api.patch(url, json={"name": "Graph Theory"}))
    assert (renamed["name"], renamed["exam_date"]) == ("Graph Theory", day(10))
    assert ok(api.patch(url, json={"exam_date": None}))["exam_date"] is None
    assert [s["name"] for s in ok(api.get("/subjects"))] == ["Graph Theory"]


def test_a_refused_change_saves_nothing(api, sid):
    db.add_subject(sid, "Cooking")
    graphs = db.add_subject(sid, "Graphs")
    ok(api.patch(f"/subjects/{graphs}", json={"name": "Cooking", "exam_date": day(9)}), 409)
    assert db.get_subject(sid, graphs)["exam_date"] is None


def test_planning_a_subject(api, sid):
    url = f"/subjects/{db.add_subject(sid, 'Graphs')}"
    plan = {"topics": ["Nodes", "Edges"], "exam_date": day(30)}
    made = ok(api.post(url + "/plan", json=plan), 201)
    assert (made["tasks"], made["sessions"], made["removed"]) == (3, 6, 0)
    assert made["messages"][0]["kind"] == "success"
    detail = ok(api.get(url))
    assert (detail["exam_date"], detail["topics_total"], detail["pending_tasks"]) == (
        day(30), 2, 3)
    assert [t["status"] for t in detail["topics"]] == ["Not started"] * 2

    before = ok(api.get("/tasks")), ok(api.get("/sessions"))
    refused = ok(api.post(url + "/plan", json={**plan, "exam_date": day(1)}), 409)
    assert "too soon" in refused["detail"]
    for bad in ({**plan, "topics": []}, {**plan, "topics": [" "]},
                {**plan, "minutes_per_topic": 33}, {"topics": ["A"]}):
        ok(api.post(url + "/plan", json=bad), 422)
    assert (ok(api.get("/tasks")), ok(api.get("/sessions"))) == before


def test_tasks_schedule_and_study_time(api, sid, finish):
    graphs = db.add_subject(sid, "Graphs")
    later = ok(api.post("/tasks", json={"title": " Later ", "deadline": day(9),
                                        "minutes": 50, "subject_id": graphs}), 201)
    soon = ok(api.post("/tasks", json={"title": "Soon", "deadline": day(1), "minutes": 25}), 201)
    assert (later["title"], later["due"]) == ("Later", {"state": "later", "days": 9})
    assert [t["title"] for t in ok(api.get("/tasks"))] == ["Soon", "Later"]

    job = finish("PUT", "/schedule", json={"task_ids": [later["id"], soon["id"]]})
    assert job["result"] == {"unscheduled": []}
    sessions = ok(api.get("/sessions"))
    assert [(s["topic"], s["state"], s["start_time"]) for s in sessions] == [
        ("Soon 1", "planned", "2030-01-05T18:00:00"),
        ("Later 1", "planned", "2030-01-05T18:30:00"),
        ("Later 2", "planned", "2030-01-05T19:00:00")]

    first = sessions[1]["id"]
    ok(api.post(f"/sessions/{first}/done"), 204)
    done = ok(api.get("/sessions", params={"state": "done"}))
    assert [(s["id"], s["completed_at"]) for s in done] == [(first, "2030-01-05T17:00:00")]
    ok(api.get("/sessions", params={"state": "wrong"}), 422)
    today = ok(api.get("/today"))
    assert (today["studied"], today["limit"], today["due_soon"]) == (25, 120, 1)
    assert "Due tomorrow: Soon" in today["reminders"]

    ok(api.post(f"/tasks/{soon['id']}/done"), 204)
    assert [t["title"] for t in ok(api.get("/tasks"))] == ["Later"]
    assert "Soon" not in {s["title"] for s in ok(api.get("/sessions"))}


def test_work_that_does_not_fit_is_reported(api, finish):
    task = ok(api.post("/tasks", json={"title": "Big", "deadline": day(0), "minutes": 600}), 201)
    job = finish("PUT", "/schedule", json={"task_ids": [task["id"]]})
    assert job["result"]["unscheduled"] == [{"title": "Big", "minutes": 480}]


@pytest.mark.parametrize("bad, status", [
    ({"title": ""}, 422), ({"minutes": 5}, 422), ({"minutes": 601}, 422),
    ({"deadline": "tomorrow"}, 422), ({"deadline": day(-1)}, 409), ({"subject_id": 99}, 404),
    ({"status": "done"}, 422)])
def test_bad_tasks_are_refused(api, bad, status):
    ok(api.post("/tasks", json={"title": "T", "deadline": day(3), "minutes": 30, **bad}), status)
    assert ok(api.get("/tasks")) == []


def test_progress(api, sid):
    graphs = db.add_subject(sid, "Graphs")
    db.add_quiz_result(sid, "Nodes", 1, 5, [("Q1", "a", "b")], graphs)
    db.add_quiz_result(sid, "nodes", 2, 5, [("Q2", "a", "b")], graphs)
    db.add_quiz_result(sid, "Rice", 5, 5)
    db.add_task(sid, "Revise", day(3), 50, graphs)
    everything = ok(api.get("/progress"))
    assert everything["average"] == 53
    one = ok(api.get("/progress", params={"subject_id": graphs}))
    assert [(t["percent"], t["level"], [a["score"] for a in t["attempts"]])
            for t in one["topics"]] == [(30, "Weak", [2, 1])]
    assert len(one["recurring"]) == 1 and one["revise"] == ["Q2", "Q1"]
    assert [(t["title"], t["due"]) for t in one["plan"]] == [
        ("Revise", {"state": "later", "days": 3})]
    db.add_interaction(sid, "user", "Q")
    db.add_interaction(sid, "assistant", "A")
    assert ok(api.get("/progress"))["questions_asked"] == 1
    ok(api.get("/progress", params={"subject_id": 99}), 404)
