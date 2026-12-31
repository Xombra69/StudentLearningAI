"""Faculty make class quizzes, and students hand them in once."""
import json
import time
from datetime import timedelta

import pytest

from app.agents import quiz_agent
from app.utils import clock
from tests.database import root
from tests.test_courses import course, join  # noqa: F401  (fixtures)
from tests.test_sign_in import add_user, as_, fake, people  # noqa: F401

QUESTIONS = [{"question": f"Question {n}", "options": ["a", "b", "c"], "answer": "a",
              "explanation": f"Because {n}"} for n in (1, 2)]


@pytest.fixture
def quiz(as_, people, course):  # noqa: F811
    """A draft with two questions."""
    add_user("Second", "student")
    add_user("Colleague", "faculty")
    join(as_, course, "student", "second", "teacher")
    made = as_("Teacher", "POST", f"/teaching/courses/{course}/quizzes", json={"topic": "Loops"})
    assert made.status_code == 201, made.text
    url = f"/teaching/quizzes/{made.json()['id']}"
    saved = as_("Teacher", "PUT", url, json={"topic": "Loops", "questions": QUESTIONS})
    assert saved.status_code == 200, saved.text
    return made.json()["id"]


@pytest.fixture
def teach(as_, quiz):  # noqa: F811
    def call(action, **body):
        return as_("Teacher", "POST", f"/teaching/quizzes/{quiz}/{action}", json=body)
    return call


def hand_in(as_, quiz, *answers, who="Student"):  # noqa: F811
    return as_(who, "POST", f"/class-quizzes/{quiz}/submit", json={"answers": answers})


def listed(as_, who="Student"):  # noqa: F811
    return as_(who, "GET", "/my-courses").json()[0]["quizzes"]


def india(**ahead):
    return (clock.now() + timedelta(**ahead)).isoformat(timespec="minutes")


def test_from_draft_to_results(as_, course, quiz, teach):  # noqa: F811
    assert listed(as_) == []                                    # nobody sees a draft
    assert as_("Student", "GET", f"/class-quizzes/{quiz}").status_code == 404
    assert teach("open").json()["state"] == "open"

    seen = as_("Student", "GET", f"/class-quizzes/{quiz}")
    assert seen.json()["questions"] == [{"question": q["question"], "options": q["options"]}
                                        for q in QUESTIONS]
    assert "Because" not in seen.text and seen.json()["course"] == "CS101 · Programming"

    assert hand_in(as_, quiz, "a").status_code == 409           # one answer is missing
    assert hand_in(as_, quiz, "a", "z").status_code == 409      # not an option
    done = hand_in(as_, quiz, "a", None).json()
    assert done["handed_in_at"] and (done["questions"], done["review"]) == ([], None)
    again = hand_in(as_, quiz, "a", "a")
    assert again.status_code == 409 and "already" in again.json()["detail"]
    assert (listed(as_)[0]["score"], listed(as_, "Second")[0]["handed_in_at"]) == (None, None)

    assert teach("publish", published=True).status_code == 409  # others can still hand in
    result = teach("close").json()
    assert {s["name"]: s["score"] for s in result["students"]} == {"Student": 1, "Second": None}
    assert [q["right"] for q in result["questions"]] == [1, 0]
    late = hand_in(as_, quiz, "a", "a", who="Second")
    assert late.status_code == 409 and "not open" in late.json()["detail"]
    assert as_("Student", "GET", f"/class-quizzes/{quiz}").json()["review"] is None

    assert teach("publish", published=True).json()["state"] == "released"
    review = as_("Student", "GET", f"/class-quizzes/{quiz}").json()["review"]
    assert (review["score"], review["total"]) == (1, 2)
    assert [(q["given"], q["correct"], q["answer"]) for q in review["questions"]] == [
        ("a", True, "a"), (None, False, "a")]
    assert (listed(as_)[0]["score"], listed(as_)[0]["total"]) == (1, 2)
    second = as_("Second", "GET", f"/class-quizzes/{quiz}")     # did not take it: no answers
    assert (second.json()["questions"], second.json()["review"]) == ([], None)

    assert teach("open").status_code == 409                     # the answers are known
    assert teach("publish", published=False).json()["state"] == "closed"
    assert listed(as_)[0]["score"] is None
    assert teach("open").json()["state"] == "open"
    # Practice results stay separate
    assert as_("Student", "GET", "/quizzes/history").json() == []
    assert as_("Student", "GET", "/quizzes/unfinished").json() == []
    assert as_("Student", "GET", f"/quizzes/{quiz}").status_code == 404
    summary = as_("Teacher", "GET", f"/teaching/courses/{course}").json()["quizzes"][0]
    assert (summary["state"], summary["questions"], summary["handed_in"]) == ("open", 2, 1)


def test_a_quiz_that_was_seen_does_not_change(as_, quiz, teach):  # noqa: F811
    url, body = f"/teaching/quizzes/{quiz}", {"topic": "New", "questions": QUESTIONS[:1]}
    teach("open")
    assert as_("Teacher", "PUT", url, json=body).status_code == 409
    assert teach("draft").json()["state"] == "draft"
    changed = as_("Teacher", "PUT", url, json=body).json()
    assert (changed["topic"], len(changed["questions"])) == ("New", 1)
    teach("open")
    hand_in(as_, quiz, "b")
    assert teach("draft").status_code == 409
    assert as_("Teacher", "DELETE", url).status_code == 409


def test_a_quiz_nobody_took_can_be_deleted(as_, quiz, teach):  # noqa: F811
    teach("open")
    assert as_("Teacher", "DELETE", f"/teaching/quizzes/{quiz}").status_code == 204
    assert as_("Teacher", "GET", f"/teaching/quizzes/{quiz}").status_code == 404
    assert root("SELECT 1 FROM app.quiz_answer_keys") == []


def test_drafts_are_checked(as_, quiz, teach):  # noqa: F811
    url = f"/teaching/quizzes/{quiz}"

    def save(**change):
        return as_("Teacher", "PUT", url,
                   json={"topic": "T", "questions": [{**QUESTIONS[0], **change}]})

    assert save(options=["a", "a "]).status_code == 409         # the same after trimming
    assert save(answer="z").status_code == 409
    for wrong in ({"options": ["a"]}, {"question": " "}, {"answer": ""}):
        assert save(**wrong).status_code == 422
    assert len(as_("Teacher", "GET", url).json()["questions"]) == 2
    assert as_("Teacher", "PUT", url, json={"topic": "T", "questions": []}).status_code == 200
    assert teach("open").status_code == 409                     # no questions


def test_opening_and_closing_times(as_, quiz, teach):  # noqa: F811
    for times in ({"closes_at": india(hours=-1)},
                  {"opens_at": india(hours=2), "closes_at": india(hours=1)}):
        assert teach("open", **times).status_code == 409
    waiting = teach("open", opens_at=india(hours=1), closes_at=india(hours=2)).json()
    assert waiting["state"] == "scheduled"
    seen = as_("Student", "GET", f"/class-quizzes/{quiz}").json()
    assert (seen["state"], seen["questions"]) == ("scheduled", [])
    assert hand_in(as_, quiz, "a", "a").status_code == 409
    assert teach("open", closes_at=india(hours=2)).json()["state"] == "open"
    root("UPDATE app.quizzes SET closes_at = now() - interval '1 hour'")
    assert listed(as_)[0]["state"] == "closed"
    assert teach("publish", published=True).json()["state"] == "released"


def test_nobody_else_reaches_a_quiz(as_, people, course, quiz, teach):  # noqa: F811
    teach("open")
    url = f"/teaching/quizzes/{quiz}"
    calls = [("GET", url, None), ("PUT", url, {"topic": "T", "questions": []}), ("DELETE", url, None),
             ("POST", url + "/open", {}), ("POST", url + "/close", None), ("POST", url + "/draft", None),
             ("POST", url + "/publish", {"published": True}),
             ("POST", f"/teaching/courses/{course}/quizzes", {"topic": "T"})]
    for method, path, body in calls:
        for who, status in (("Colleague", 404), ("Student", 403), ("Admin", 403)):
            assert as_(who, method, path, json=body).status_code == status, (who, method, path)
    generate = f"/teaching/courses/{course}/quizzes/generate"
    assert as_("Colleague", "POST", generate, data={"topic": "T", "text": "x"}).status_code == 404
    assert as_("Outsider", "GET", f"/class-quizzes/{quiz}").status_code == 404
    assert hand_in(as_, quiz, "a", "a", who="Outsider").status_code == 404
    assert as_("Teacher", "GET", "/teaching/quizzes/nonsense").status_code == 404


def test_a_student_with_quiz_results_stays_in_the_course(as_, people, course, quiz, teach):  # noqa: F811
    teach("open")
    hand_in(as_, quiz, "a", "a")
    url = f"/admin/courses/{course}/people/"
    assert as_("Admin", "DELETE", url + str(people["Student"])).status_code == 409


# ---- Written with AI ----

@pytest.fixture
def ai(monkeypatch):
    prompts = []

    def ask(prompt, timeout=30):
        prompts.append(prompt)
        n = len(prompts) * 100
        return json.dumps([{"question": f"Unique zeta{n + i} number{n + i}", "options": [1, 2, 3, 4],
                            "answer": 1, "explanation": "Because."} for i in range(7)])

    monkeypatch.setattr(quiz_agent, "ask_llm", ask)
    return prompts


def generate(as_, course, **sent):  # noqa: F811
    response = as_("Teacher", "POST", f"/teaching/courses/{course}/quizzes/generate", **sent)
    if response.status_code != 202:
        return response
    job = response.json()
    for _ in range(500):
        if job["status"] in ("finished", "failed"):
            return job
        time.sleep(0.02)
        job = as_("Teacher", "GET", f"/jobs/{job['id']}").json()
    raise AssertionError("The job did not finish")


def test_ai_writes_a_draft(as_, course, quiz, ai):  # noqa: F811
    job = generate(as_, course, data={"topic": "Cells", "count": "5", "text": "All about cells"})
    made = as_("Teacher", "GET", f"/teaching/quizzes/{job['result']['quiz_id']}").json()
    assert (made["state"], len(made["questions"])) == ("draft", 5)      # never opens by itself
    assert made["questions"][0]["answer"] == "1"
    assert "All about cells" in ai[0] and "- Question 1" in ai[0]       # not asked again
    assert listed(as_) == []
    file = generate(as_, course, data={"topic": "Cells"}, files={"file": ("a.md", b"From a file")})
    assert file["status"] == "finished" and "From a file" in ai[1]


def test_unusable_material(as_, course, quiz, ai):  # noqa: F811
    for sent in ({"data": {"topic": "T"}},
                 {"data": {"topic": "T"}, "files": {"file": ("a.exe", b"x")}}):
        assert generate(as_, course, **sent).status_code == 409
    broken = generate(as_, course, data={"topic": "T"}, files={"file": ("a.pdf", b"x")})
    assert (broken["status"], broken["error"]) == ("failed", "The file could not be read.")
    assert ai == []


def test_a_long_text_is_shortened_to_the_topic():
    pages = ["filler words " * 5000 + "photosynthesis happens in leaves " + "other words " * 5000]
    chosen = quiz_agent.closest_passages("Photosynthesis", pages)
    assert len(chosen) == 80 and any("photosynthesis" in p["text"] for p in chosen)


def test_released_results_count_in_the_history_and_progress(as_, quiz, teach):  # noqa: F811
    def history():
        return as_("Student", "GET", "/quizzes/history").json()

    teach("open")
    hand_in(as_, quiz, "a", None)
    teach("close")
    assert history() == []                                      # not before the results are out
    teach("publish", published=True)
    seen, = history()
    subject, = as_("Student", "GET", "/subjects").json()
    assert (seen["id"], seen["kind"], seen["topic"], seen["score"], seen["total"]) == (
        quiz, "class", "Loops", 1, 2)
    assert (seen["subject_id"], subject["quizzes"]) == (subject["id"], 1)
    assert "Loops" in as_("Student", "GET", "/progress").text
    assert as_("Second", "GET", "/quizzes/history").json() == []
    teach("publish", published=False)
    assert history() == []
