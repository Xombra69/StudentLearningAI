"""Background jobs: limits, failures, restarts and usage records."""
import threading
import time
from types import SimpleNamespace

import pytest

from app import config
from app.core.errors import NotFound, RuleError
from app.services import job_kinds, jobs
from app.utils import llm_client
from tests.database import add_student, root


@pytest.fixture
def kind(monkeypatch):
    """Adds a job kind called 'test' that runs the given function."""
    def add(function):
        monkeypatch.setitem(job_kinds.KINDS, "test",
                            lambda student_id, job_id, params, progress: function(progress))
    return add


def runs():
    return root("SELECT * FROM app.agent_runs")


def test_job_from_start_to_finish(sid, kind):
    seen = []

    def work(progress):
        progress(1, 2)
        seen.append(jobs.current(sid))
        return {"done": True}

    kind(work)
    job = jobs.create(sid, "test", {})
    assert (job["status"], job["result"]) == ("waiting", None)
    assert jobs.run_next() and not jobs.run_next()
    assert (seen[0]["status"], seen[0]["step"], seen[0]["steps"]) == ("running", 1, 2)
    done = jobs.get(sid, job["id"])
    assert (done["status"], done["result"], done["error"]) == ("finished", {"done": True}, None)
    assert jobs.current(sid) is None


def test_one_job_at_a_time_per_student(sid, kind):
    kind(lambda progress: {})
    other = add_student("Other", "BSc")
    jobs.create(sid, "test", {})
    with pytest.raises(RuleError, match="still being worked on"):
        jobs.create(sid, "test", {})
    jobs.create(other, "test", {})
    while jobs.run_next():
        pass
    jobs.create(sid, "test", {})


def test_daily_ai_limit(sid, kind, monkeypatch):
    kind(lambda progress: {})
    monkeypatch.setattr(jobs, "AI_JOBS_PER_DAY", 2)
    for _ in range(2):
        jobs.create(sid, "test", {})
        jobs.run_next()
    with pytest.raises(RuleError, match="today's 2 AI requests"):
        jobs.create(sid, "test", {})
    assert jobs.current(sid) is None                    # the refused job was not saved
    jobs.create(sid, "test", {}, uses_ai=False)         # reading files is still allowed
    jobs.run_next()
    root("UPDATE app.jobs SET created_at = '2000-01-01T10:00:00Z'")      # the next day
    jobs.create(sid, "test", {})


@pytest.mark.parametrize("error, shown", [
    (RuleError("Add a file first."), "Add a file first."),
    (NotFound("Subject"), "Subject not found"),
    (ValueError("secret C:/path"), "This could not be finished. Try again in a minute.")])
def test_failures_show_only_safe_messages(sid, kind, error, shown):
    def work(progress):
        raise error

    kind(work)
    job = jobs.create(sid, "test", {})
    jobs.run_next()
    failed = jobs.get(sid, job["id"])
    assert (failed["status"], failed["error"], failed["result"]) == ("failed", shown, None)
    assert runs()[0]["outcome"] == "failed"


def test_interrupted_job_runs_again_once(sid, kind):
    kind(lambda progress: {"done": True})
    job = jobs.create(sid, "test", {})
    jobs._take_next()                       # the server stops while it is running
    jobs.recover()
    assert jobs.get(sid, job["id"])["status"] == "waiting"
    jobs._take_next()                       # and stops again
    jobs.recover()
    failed = jobs.get(sid, job["id"])
    assert (failed["status"], failed["error"]) == ("failed", "This was interrupted. Try again.")
    jobs.create(sid, "test", {})            # the student is not stuck


def test_recover_keeps_waiting_uploads_and_removes_the_rest(sid):
    job = jobs.create(sid, "files", {"subject_id": 1, "names": []}, uses_ai=False)
    for name in (job["id"], "left-over"):
        (config.UPLOAD_DIR / name).mkdir(parents=True)
    jobs.recover()
    assert [f.name for f in config.UPLOAD_DIR.iterdir()] == [job["id"]]


def test_ai_usage_is_recorded_without_any_text(sid, kind, monkeypatch):
    meta = SimpleNamespace(prompt_token_count=100, candidates_token_count=20,
                           thoughts_token_count=5)

    class Client:
        def __init__(self, **kwargs):
            self.models = self

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def generate_content(self, **kwargs):
            return SimpleNamespace(text="Reply", usage_metadata=meta)

    monkeypatch.setattr(llm_client.genai, "Client", Client)
    monkeypatch.setattr(llm_client, "GEMINI_API_KEY", "test")
    kind(lambda progress: {"a": llm_client.ask_llm("private 1"), "b": llm_client.ask_llm("2")})
    jobs.create(sid, "test", {})
    jobs.run_next()
    run = runs()[0]
    assert (run["calls"], run["input_tokens"], run["output_tokens"]) == (2, 200, 50)
    assert "private" not in str(run) and "Reply" not in str(run)


def test_missing_key_is_a_clear_error(monkeypatch):
    monkeypatch.setattr(llm_client, "GEMINI_API_KEY", "")
    with pytest.raises(RuntimeError, match="GEMINI_API_KEY is not set"):
        llm_client.ask_llm("Hello")


def test_files_lost_in_a_restart_are_explained(sid):
    """The free server forgets files on its own disk whenever it restarts."""
    job = jobs.create(sid, "files", {"subject_id": 1, "names": ["a.txt"]}, uses_ai=False)
    assert jobs.run_next()
    assert "Add them again" in jobs.get(sid, job["id"])["error"]


def test_a_long_file_does_not_hold_up_other_jobs(sid, kind, monkeypatch):
    reading, let_go = threading.Event(), threading.Event()

    def slow_file(student_id, job_id, params, progress):
        reading.set()
        assert let_go.wait(20)
        return {"files": []}

    monkeypatch.setitem(job_kinds.KINDS, "files", slow_file)
    kind(lambda progress: {"done": True})
    other = add_student("Other", "BSc")
    file_job = jobs.create(sid, "files", {}, uses_ai=False)
    worker = jobs.Worker()
    worker.start()
    try:
        assert reading.wait(10)
        quick = jobs.create(other, "test", {})
        deadline = time.monotonic() + 10
        while jobs.get(other, quick["id"])["status"] != "finished":
            assert time.monotonic() < deadline, "the quick job waited for the file"
            time.sleep(0.05)
        assert jobs.get(sid, file_job["id"])["status"] == "running"
    finally:
        let_go.set()
        worker.stop()
    assert jobs.get(sid, file_job["id"])["status"] == "finished"
