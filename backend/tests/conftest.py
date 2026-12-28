"""Shared test setup: every test gets its own empty database and library.

Tests never touch the real data folder and can never call Gemini."""
import re
import time
import zlib

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app import config
from app.database import db
from app.main import app
from app.rag import ingest, retriever
from app.utils import llm_client


class FakeModel:
    """Tiny stand-in for the embedding model, so tests need no download."""

    def vector(self, text):
        v = np.zeros(64)
        for word in re.findall(r"[a-z0-9]+", text.lower()):
            v[zlib.crc32(word.encode()) % 64] += 1
        return v

    def embed(self, texts, batch_size=None):
        return [self.vector(t) for t in texts]

    def query_embed(self, question):
        return [self.vector(question)]


def no_gemini(*args, **kwargs):
    pytest.fail("A test tried to call Gemini")


@pytest.fixture(autouse=True)
def sandbox(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "test.db")
    monkeypatch.setattr(ingest, "LIBRARY_DIR", tmp_path / "libraries")
    monkeypatch.setattr(ingest, "LEGACY_DIR", tmp_path / "knowledge_base")
    monkeypatch.setattr(ingest, "LEGACY_INDEX", tmp_path / "index.npz")
    monkeypatch.setattr(retriever, "INDEX_DIR", tmp_path / "indexes")
    monkeypatch.setattr(config, "UPLOAD_DIR", tmp_path / "uploads")
    monkeypatch.setattr(retriever, "get_model", FakeModel)
    monkeypatch.setattr(llm_client.genai, "Client", no_gemini)
    db.init_db()
    return tmp_path


@pytest.fixture
def sid():
    return db.add_student("Test", "BSc")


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
