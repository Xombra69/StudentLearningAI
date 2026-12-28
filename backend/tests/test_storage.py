"""Supabase file storage, with a pretend Supabase."""
import httpx
import pytest

from app import config, storage
from scripts import setup_storage

KEY = "sb_secret_test"


class Supabase:
    def __init__(self):
        self.files, self.buckets, self.failures, self.requests = {}, {}, [], []
        self.leaky = False

    def __call__(self, request):
        self.requests.append(request)
        if self.failures:
            failure = self.failures.pop(0)
            if isinstance(failure, Exception):
                raise failure
            return httpx.Response(failure)
        path = request.url.path.removeprefix("/storage/v1/")
        if request.headers.get("apikey") != KEY:
            return httpx.Response(200 if self.leaky else 400)
        if path.startswith("bucket"):
            if request.method == "GET":
                return httpx.Response(200, json=list(self.buckets.values()))
            import json
            name = path.partition("/")[2] or "library"
            self.buckets[name] = {**json.loads(request.content), "id": name}
            return httpx.Response(200, json={})
        name = path.removeprefix("object/").removeprefix("authenticated/")
        if request.method == "POST":
            self.files[name] = request.content
            return httpx.Response(200, json={})
        if name not in self.files:
            return httpx.Response(400, json={"statusCode": "404", "error": "not_found"})
        found = self.files.pop(name) if request.method == "DELETE" else self.files[name]
        return httpx.Response(200, content=found)


@pytest.fixture
def supabase(monkeypatch):
    fake = Supabase()
    transport = httpx.MockTransport(fake)
    monkeypatch.setattr(config, "SUPABASE_SECRET_KEY", KEY)
    monkeypatch.setenv("APP_DATABASE_URL",
                       "postgresql://app_backend.abc123:pw@x.pooler.supabase.com:5432/postgres")
    real = httpx.Client
    monkeypatch.setattr(storage.httpx, "Client", lambda **o: real(transport=transport, **o))
    monkeypatch.setattr(setup_storage.httpx, "get",
                        lambda url, timeout: real(transport=transport).get(url))
    storage.client.cache_clear()
    yield fake
    storage.client.cache_clear()


def test_save_read_and_delete(supabase):
    path = storage.new_path(7)
    storage.save(path, b"data")
    assert supabase.files == {f"library/{path}": b"data"}
    assert storage.read(path) == b"data"
    storage.delete(path)
    storage.delete(path)                # already gone is fine
    assert supabase.files == {}
    with pytest.raises(storage.StorageError):
        storage.read(path)
    assert {r.url.host for r in supabase.requests} == {"abc123.supabase.co"}


def test_short_problems_are_tried_again(supabase):
    supabase.failures = [503, httpx.ConnectError("x")]
    storage.save("1/a", b"data")
    assert supabase.files == {"library/1/a": b"data"}


def test_refusals_are_not_repeated_and_reveal_nothing(supabase):
    supabase.failures = [403]
    with pytest.raises(storage.StorageError) as error:
        storage.save("1/a", b"data")
    assert len(supabase.requests) == 1 and KEY not in str(error.value)


def test_an_unused_file_never_breaks_a_request(supabase):
    supabase.failures = [500] * 3
    storage.discard("1/a")
    assert len(supabase.requests) == 3


def test_other_kinds_of_key_are_refused(supabase, monkeypatch):
    monkeypatch.setattr(config, "SUPABASE_SECRET_KEY", "sb_publishable_x")
    with pytest.raises(storage.StorageError, match="must start with sb_secret_"):
        storage.read("1/a")


def test_set_up_makes_a_private_bucket_and_cleans_up(supabase, capsys):
    supabase.buckets["library"] = {"id": "library", "public": True}
    for expected in ("Corrected", "Checked"):
        setup_storage.main()
        assert expected in capsys.readouterr().out
        assert supabase.buckets["library"]["public"] is False and supabase.files == {}


def test_set_up_stops_if_files_are_open_to_everyone(supabase):
    supabase.leaky = True
    with pytest.raises(SystemExit, match="DANGER"):
        setup_storage.main()
    assert supabase.files == {}
