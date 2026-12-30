"""Shared test setup: every test gets its own empty database and library.

Tests never touch the real data folder and can never call Gemini."""
import re
import time
import zlib

import numpy as np
import pytest
from fastapi.testclient import TestClient

from scripts import local_postgres

local_postgres.start()      # before the app can read any other database address

from app import config, firebase, storage  # noqa: E402
from app.main import app  # noqa: E402
from app.rag import retriever  # noqa: E402
from app.utils import llm_client  # noqa: E402
from tests import database  # noqa: E402


class FakeModel:
    """Tiny stand-in for the embedding model, so tests need no download."""

    def vector(self, text):
        v = np.zeros(384)
        for word in re.findall(r"[a-z0-9]+", text.lower()):
            v[zlib.crc32(word.encode()) % 384] += 1
        return v

    def embed(self, texts, batch_size=None):
        return [self.vector(t) for t in texts]

    def query_embed(self, question):
        return [self.vector(question)]


def no_gemini(*args, **kwargs):
    pytest.fail("A test tried to call Gemini")


def no_firebase(*args, **kwargs):
    pytest.fail("A test tried to call Firebase")


@pytest.fixture(autouse=True)
def sandbox(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "FILES_DIR", tmp_path / "files")
    monkeypatch.setattr(config, "UPLOAD_DIR", tmp_path / "uploads")
    monkeypatch.setattr(retriever, "get_model", FakeModel)
    monkeypatch.setattr(llm_client.genai, "Client", no_gemini)
    monkeypatch.setattr(firebase, "settings", lambda: {"project_id": "test-project"})
    monkeypatch.setattr(firebase, "call", no_firebase)
    monkeypatch.setattr(firebase, "push", no_firebase)
    monkeypatch.setattr(firebase, "_get_certs", no_firebase)
    database.empty()
    return tmp_path


@pytest.fixture
def sid():
    return database.add_student("Test", "BSc")


@pytest.fixture
def server(monkeypatch):
    from app.core.identity import HOST_MARKERS
    monkeypatch.setattr(config, "APP_ENV", "local")
    for name in HOST_MARKERS:
        monkeypatch.delenv(name, raising=False)
    with TestClient(app, base_url="http://localhost", raise_server_exceptions=False) as client:
        yield client


@pytest.fixture
def api(server, sid):
    """The API, used by the test student."""
    server.headers["X-Test-Student"] = str(sid)
    return server


@pytest.fixture
def finish(api):
    """Send a request that starts a job, wait for it, and return the finished job."""
    def run(method, url, **kwargs):
        response = api.request(method, url, **kwargs)
        assert response.status_code == 202, response.text
        job = response.json()
        for _ in range(500):
            if job["status"] in ("finished", "failed"):
                return job
            time.sleep(0.02)
            job = api.get(f"/jobs/{job['id']}").json()
        raise AssertionError("The job did not finish")
    return run
