"""Shared test setup: every test gets its own empty database and library.

Tests never touch the real data folder and can never call Gemini."""
import re
import zlib

import numpy as np
import pytest
from streamlit.testing.v1 import AppTest

from database import db
from rag import ingest, retriever
from utils import llm_client


class FakeModel:
    """Tiny stand-in for the embedding model, so tests need no download."""

    def vector(self, text):
        v = np.zeros(64)
        for word in re.findall(r"[a-z0-9]+", text.lower()):
            v[zlib.crc32(word.encode()) % 64] += 1
        return v

    def embed(self, texts):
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
    monkeypatch.setattr(retriever, "get_model", FakeModel)
    monkeypatch.setattr(llm_client.genai, "Client", no_gemini)
    db.init_db()
    return tmp_path


@pytest.fixture
def sid():
    return db.add_student("Test", "BSc")


@pytest.fixture
def open_page(sid):
    """Open one page of the app as the test student."""
    def start(page, **state):
        app = AppTest.from_function(page, default_timeout=30)
        app.session_state["student_id"] = sid
        app.session_state["nav_pages"] = {}
        for key, value in state.items():
            app.session_state[key] = value
        app.run()
        assert not app.exception
        return app
    return start
