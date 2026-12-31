"""Signing in, roles, and accounts, with a pretend Firebase."""
import base64
import json
import time

import httpx
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from google.auth import crypt, jwt

from app import config, firebase
from app.core import identity
from scripts import accounts as script
from tests.database import root

PROJECT = "test-project"


def make_key():
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                serialization.NoEncryption())
    public = key.public_key().public_bytes(serialization.Encoding.PEM,
                                           serialization.PublicFormat.SubjectPublicKeyInfo)
    return crypt.RSASigner.from_string(private, "google-key"), public.decode()


SIGNER, PUBLIC = make_key()
OTHER_SIGNER, _ = make_key()


def token(uid, signer=SIGNER, key_id=None, **changes):
    now = int(time.time())
    claims = {"iss": f"https://securetoken.google.com/{PROJECT}", "aud": PROJECT, "sub": uid,
              "iat": now - 5, "exp": now + 3600, "auth_time": now - 5, **changes}
    return jwt.encode(signer, {k: v for k, v in claims.items() if v is not None},
                      key_id=key_id).decode()


class Firebase:
    """Remembers accounts by ID."""

    def __init__(self):
        self.accounts, self.emails, self.failing, self.made = {}, [], set(), 0

    def call(self, method, path, body=None):
        action = path.partition("/accounts")[2]
        if action in self.failing:
            raise firebase.FirebaseError("INTERNAL_ERROR")
        if action == ":lookup":
            found = [u for u, a in self.accounts.items() if a["email"] == body["email"][0]]
            return {"users": [{"localId": u} for u in found]} if found else {}
        if action == "":
            self.made += 1
            uid = f"uid-{self.made}"
            self.accounts[uid] = {"email": body["email"], "disabled": False}
            return {"localId": uid}
        if action == ":delete":
            del self.accounts[body["localId"]]
        elif action == ":update":
            self.accounts[body["localId"]]["disabled"] = body["disableUser"]
        elif action == ":sendOobCode":
            assert body["requestType"] == "PASSWORD_RESET"
            self.emails.append(body["email"])
        else:
            raise AssertionError(path)
        return {}


@pytest.fixture
def fake(monkeypatch):
    fake = Firebase()
    monkeypatch.setattr(firebase, "call", fake.call)
    monkeypatch.setattr(firebase, "_get_certs", lambda key_id: {"google-key": PUBLIC})
    return fake


def add_user(name, role, institution="College"):
    found = root("SELECT id FROM app.institutions WHERE name = %s", (institution,)) or root(
        "INSERT INTO app.institutions (name) VALUES (%s) RETURNING id", (institution,))
    user = root("INSERT INTO app.users (institution_id, email, name, role, firebase_uid) "
                "VALUES (%s, %s, %s, %s, %s) RETURNING id",
                (found[0]["id"], f"{name.lower()}@test.invalid", name, role, name))[0]["id"]
    if role != "admin":
        root(f"INSERT INTO app.{role}_profiles (user_id, institution_id) VALUES (%s, %s)",
             (user, found[0]["id"]))
    return user


@pytest.fixture
def people(fake):
    return {name: add_user(name, role, where) for name, role, where in [
        ("Admin", "admin", "College"), ("Teacher", "faculty", "College"),
        ("Student", "student", "College"), ("Outsider", "student", "Elsewhere"),
        ("Rival", "admin", "Elsewhere")]}


@pytest.fixture
def as_(server, people):
    """as_("Admin", "GET", "/account") makes a request signed in as that person."""
    def request(uid, method, url, **kwargs):
        return server.request(method, url, headers={"Authorization": f"Bearer {token(uid)}"}, **kwargs)
    return request


# ---- Tokens ----

def test_signing_in(as_, people):
    for name, role in (("Admin", "admin"), ("Teacher", "faculty"), ("Student", "student")):
        response = as_(name, "GET", "/account")
        assert response.json() == {"id": people[name], "name": name, "role": role}


def unsigned(uid):
    def part(value):
        return base64.urlsafe_b64encode(json.dumps(value).encode()).rstrip(b"=").decode()
    claims = jwt.decode(token(uid), verify=False)
    return f"{part({'alg': 'none', 'kid': 'google-key'})}.{part(claims)}."


def changed(uid):
    head, body, signature = token("Student").split(".")
    return ".".join([head, token(uid).split(".")[1], signature])


NOW = time.time()
BAD = {
    "nonsense": lambda: "abc", "three parts": lambda: "a.b.c", "unsigned": lambda: unsigned("Admin"),
    "changed person": lambda: changed("Admin"),
    "signed by someone else": lambda: token("Admin", OTHER_SIGNER),
    "unknown key": lambda: token("Admin", key_id="other"),
    "expired": lambda: token("Admin", iat=int(NOW) - 7200, exp=int(NOW) - 3600),
    "another project": lambda: token("Admin", aud="other"),
    "another issuer": lambda: token("Admin", iss="https://securetoken.google.com/other"),
    "from the future": lambda: token("Admin", iat=int(NOW) + 900, exp=int(NOW) + 4000),
    "signed in later": lambda: token("Admin", auth_time=int(NOW) + 900),
    "no sign-in time": lambda: token("Admin", auth_time=None),
    "nobody": lambda: token(""), "not text": lambda: token(5), "no person": lambda: token(None)}


@pytest.mark.parametrize("kind", BAD)
def test_bad_tokens_are_refused(server, people, kind):
    response = server.get("/account", headers={"Authorization": f"Bearer {BAD[kind]()}"})
    assert (response.status_code, response.json()) == (401, {"detail": "Sign in again"})


def test_a_bad_token_is_not_rescued_by_the_test_header(server, people):
    response = server.get("/me", headers={"Authorization": "Bearer abc",
                                          "X-Test-Student": str(people["Student"])})
    assert response.status_code == 401


def test_a_firebase_account_we_did_not_create_has_no_access(as_):
    assert as_("Stranger", "GET", "/account").status_code == 403


def test_the_test_header_only_works_on_this_computer(server, people, monkeypatch):
    header = {"X-Test-Student": str(people["Student"])}
    assert server.get("/me", headers=header).status_code == 200
    monkeypatch.setattr(config, "APP_ENV", "production")
    assert server.get("/me", headers=header).status_code == 401


def test_google_keys_are_kept_and_renewed(monkeypatch):
    asked = []

    def get(url, timeout):
        asked.append(url)
        return httpx.Response(200, json={f"key-{len(asked)}": "x"}, request=httpx.Request("GET", url),
                              headers={"cache-control": "public, max-age=1000"})

    monkeypatch.undo()          # use the real function
    monkeypatch.setattr(firebase.httpx, "get", get)
    clock = [5000.0]
    monkeypatch.setattr(firebase.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(firebase, "_certs", {"keys": {}, "until": 0.0, "asked": 0.0})
    for key, wait, expected in (("key-1", 0, 1), ("key-1", 500, 1), ("key-2", 0, 2),
                                ("made-up", 0, 2), ("key-2", 999, 2), ("key-2", 2, 3)):
        clock[0] += wait
        firebase._get_certs(key)
        assert len(asked) == expected, (key, wait)


# ---- Roles ----

def test_each_role_only_reaches_its_own_requests(as_, server):
    paths = server.get("/openapi.json").json()["paths"]
    for path, methods in paths.items():
        if path in ("/health", "/account") or path.startswith(
                ("/hand-in-files", "/question-files", "/photos")):    # see test_hand_ins, test_photos
            continue
        owner = {"admin": "Admin", "teaching": "Teacher"}.get(path.split("/")[1], "Student")
        blocked = {"Admin", "Teacher", "Student"} - {owner}
        if path.startswith("/jobs"):        # faculty have background jobs too
            blocked.remove("Teacher")
        if path.startswith("/announcements"):       # everyone reads them, students never write
            blocked = {"Student"}
        for method in methods:
            for name in blocked if (path, method) != ("/announcements", "get") else ():
                response = as_(name, method, path.replace("{", "").replace("}", ""))
                assert response.status_code == 403, (name, method, path)


def test_students_use_the_api_with_their_token(as_, people):
    assert as_("Student", "POST", "/notes", json={"title": "Maths", "content": "Text"}).status_code == 201
    assert [n["title"] for n in as_("Student", "GET", "/notes").json()] == ["Maths"]
    assert as_("Outsider", "GET", "/notes").json() == []


# ---- Accounts ----

NEW = {"name": "Asha", "email": " Asha@Test.Invalid ", "role": "student", "programme": "BSc"}


def test_an_administrator_adds_a_student(as_, fake):
    made = as_("Admin", "POST", "/admin/people", json=NEW)
    assert made.status_code == 201
    person = made.json()
    assert {k: person[k] for k in ("email", "role", "active", "can_sign_in", "email_sent")} == {
        "email": "asha@test.invalid", "role": "student", "active": True, "can_sign_in": True,
        "email_sent": True}
    assert fake.emails == ["asha@test.invalid"]
    assert as_("uid-1", "GET", "/me").json()["course"] == "BSc"
    log = root("SELECT actor_id, action FROM app.audit_logs WHERE record_id = %s ORDER BY id",
               (person["id"],))
    assert log[0]["action"] == "insert" and log[0]["actor_id"] is not None


@pytest.mark.parametrize("role", ["faculty", "admin"])
def test_other_roles_can_be_added(as_, role):
    assert as_("Admin", "POST", "/admin/people", json={**NEW, "role": role}).status_code == 201
    assert as_("uid-1", "GET", "/account").json()["role"] == role


def test_an_account_someone_made_earlier_is_not_trusted(as_, fake):
    """Otherwise a stranger could sign up first with a student's address."""
    fake.accounts["stranger"] = {"email": "asha@test.invalid", "disabled": False}
    assert as_("Admin", "POST", "/admin/people", json=NEW).status_code == 201
    assert list(fake.accounts) == ["uid-1"]
    assert as_("stranger", "GET", "/account").status_code == 403


@pytest.mark.parametrize("email", ["student@test.invalid", "RIVAL@test.invalid"])
def test_an_address_in_use_is_refused_and_firebase_is_not_touched(as_, fake, email):
    fake.accounts["Student"] = {"email": email.lower(), "disabled": False}
    response = as_("Admin", "POST", "/admin/people", json={**NEW, "email": email})
    assert response.status_code == 409 and "already has an account" in response.json()["detail"]
    assert list(fake.accounts) == ["Student"]


@pytest.mark.parametrize("change", [
    {"email": "nobody"}, {"email": "a b@test.invalid"}, {"role": "owner"}, {"name": " "},
    {"institution_id": 1}])
def test_wrong_details_are_refused(as_, fake, change):
    assert as_("Admin", "POST", "/admin/people", json={**NEW, **change}).status_code == 422
    assert fake.accounts == {}


def test_nothing_is_saved_if_firebase_fails(as_, fake):
    fake.failing = {""}
    assert as_("Admin", "POST", "/admin/people", json=NEW).status_code == 503
    assert root("SELECT 1 FROM app.users WHERE email = 'asha@test.invalid'") == []
    fake.failing = {":sendOobCode"}         # the account is kept, and the email can be repeated
    assert as_("Admin", "POST", "/admin/people", json=NEW).json()["email_sent"] is False


def test_administrators_only_reach_their_own_institution(as_, people):
    assert {p["name"] for p in as_("Admin", "GET", "/admin/people").json()} == {
        "Admin", "Teacher", "Student"}
    assert [p["name"] for p in as_("Admin", "GET", "/admin/people?role=faculty").json()] == ["Teacher"]
    url = f"/admin/people/{people['Outsider']}"
    assert as_("Admin", "PATCH", url, json={"active": False}).status_code == 404
    assert as_("Admin", "POST", url + "/invite").status_code == 404
    assert as_("Outsider", "GET", "/account").status_code == 200


def test_switching_an_account_off_and_on(as_, people, fake):
    fake.accounts["Student"] = {"email": "x", "disabled": False}
    url = f"/admin/people/{people['Student']}"
    assert as_("Admin", "PATCH", url, json={"active": False}).json()["active"] is False
    assert fake.accounts["Student"]["disabled"]
    assert as_("Student", "GET", "/me").status_code == 403          # with the same token
    assert as_("Admin", "POST", url + "/invite").status_code == 409
    assert as_("Admin", "PATCH", url, json={"active": True, "name": "New"}).json()["name"] == "New"
    assert as_("Student", "GET", "/me").status_code == 200


def test_firebase_problems_never_keep_someone_signed_in(as_, people, fake):
    fake.failing = {":update"}
    url = f"/admin/people/{people['Student']}"
    assert as_("Admin", "PATCH", url, json={"active": False}).status_code == 200
    assert as_("Student", "GET", "/me").status_code == 403
    assert as_("Admin", "PATCH", url, json={"active": True}).status_code == 503
    assert as_("Student", "GET", "/me").status_code == 403


def test_the_last_administrator_stays(as_, people, fake):
    fake.accounts["Admin"] = {"email": "x", "disabled": False}
    url = f"/admin/people/{people['Admin']}"
    response = as_("Admin", "PATCH", url, json={"active": False})
    assert response.status_code == 409 and "at least one" in response.json()["detail"]
    assert not fake.accounts["Admin"]["disabled"]
    add_user("Second", "admin")
    assert as_("Admin", "PATCH", url, json={"active": False}).json()["active"] is False
    assert as_("Admin", "GET", "/account").status_code == 403


# ---- The script for the first administrator ----

@pytest.fixture
def answers(monkeypatch, fake):
    monkeypatch.setattr(firebase, "turn_off_sign_up", lambda: True)
    monkeypatch.setattr(firebase, "require_long_passwords", lambda: True)

    def give(*replies):
        replies = iter(replies)
        monkeypatch.setattr("builtins.input", lambda question: next(replies))
    return give


def test_long_passwords_are_required_once(monkeypatch):
    kept = {}

    def call(method, path, body=None):
        kept.update(body or {})
        return kept
    monkeypatch.setattr(firebase, "settings", lambda: {"project_id": PROJECT})
    monkeypatch.setattr(firebase, "call", call)
    assert firebase.require_long_passwords() is True
    assert firebase.require_long_passwords() is False


def test_first_administrator(server, answers, fake):
    root("INSERT INTO app.institutions (name) VALUES ('College')")
    answers("Head", "Head@Test.Invalid")
    script.main(["admin"])
    assert fake.emails == ["head@test.invalid"]
    signed_in = server.get("/account", headers={"Authorization": f"Bearer {token('uid-1')}"})
    assert signed_in.json()["role"] == "admin"


def test_the_first_administrator_of_a_new_database(server, answers, fake):
    answers("New College", "Head", "head@test.invalid")
    script.main(["admin"])
    assert [r["name"] for r in root("SELECT name FROM app.institutions")] == ["New College"]
    signed_in = server.get("/account", headers={"Authorization": f"Bearer {token('uid-1')}"})
    assert signed_in.json()["role"] == "admin"


def test_a_moved_profile_gets_its_owners_address(server, sid, answers, fake):
    answers("owner@test.invalid")
    script.main(["student", str(sid)])
    signed_in = server.get("/me", headers={"Authorization": f"Bearer {token('uid-1')}"})
    assert signed_in.json()["id"] == sid
    with pytest.raises(SystemExit, match="already has an account"):
        script.main(["student", str(sid)])


def test_the_script_changes_nothing_after_a_mistake(sid, answers, fake):
    before = root("SELECT * FROM app.users")
    answers("not an address")
    with pytest.raises(SystemExit, match="not an email"):
        script.main(["student", str(sid)])
    fake.failing = {""}
    answers("owner@test.invalid")
    with pytest.raises(firebase.FirebaseError):
        script.main(["student", str(sid)])
    assert root("SELECT * FROM app.users") == before


# ---- Starting ----

GOOD = {"APP_DATABASE_URL": "x", "SUPABASE_SECRET_KEY": "x", "FIREBASE_ADMIN_JSON": "x",
        "WEB_ORIGINS": "https://example.com", "DATABASE_URL": ""}


@pytest.fixture
def production(monkeypatch):
    monkeypatch.setattr(config, "APP_ENV", "production")
    monkeypatch.setattr(config, "ALLOWED_HOSTS", ["api.example.com"])
    monkeypatch.setattr(config, "WEB_ORIGINS", ["https://example.com"])
    for name, value in GOOD.items():
        monkeypatch.setenv(name, value)
    return monkeypatch


def test_a_server_starts_only_with_safe_settings(production):
    identity.check_safe_to_start()
    for name in GOOD:
        with production.context() as m:
            m.setenv(name, "x" if name == "DATABASE_URL" else "")
            with pytest.raises(RuntimeError, match=name):
                identity.check_safe_to_start()
    for name, value in (("WEB_ORIGINS", ["http://example.com"]), ("WEB_ORIGINS", ["https://*"]),
                        ("ALLOWED_HOSTS", ["*"]),
                        ("ALLOWED_HOSTS", ["localhost"])):
        with production.context() as m:
            m.setattr(config, name, value)
            with pytest.raises(RuntimeError, match=name):
                identity.check_safe_to_start()


def test_local_settings_are_refused_on_a_server(monkeypatch):
    for name in identity.HOST_MARKERS:
        monkeypatch.delenv(name, raising=False)
    identity.check_safe_to_start()
    monkeypatch.setenv("RENDER", "true")
    with pytest.raises(RuntimeError, match="looks like a server"):
        identity.check_safe_to_start()
    for value in ("", "Local", "test"):
        monkeypatch.setattr(config, "APP_ENV", value)
        with pytest.raises(RuntimeError, match="Set APP_ENV"):
            identity.check_safe_to_start()
