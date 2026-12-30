"""Everything that talks to Firebase: checking sign-ins, and managing accounts.

Firebase only knows emails and passwords. Roles are kept in our own database."""
import json
import re
import threading
import time
from functools import lru_cache

import httpx
from google.auth import jwt
from google.auth.exceptions import GoogleAuthError
from google.auth.transport.requests import Request
from google.oauth2 import service_account

from app import config

CERTS_URL = "https://www.googleapis.com/robot/v1/metadata/x509/securetoken@system.gserviceaccount.com"
API = "https://identitytoolkit.googleapis.com"
SCOPES = ["https://www.googleapis.com/auth/identitytoolkit",
          "https://www.googleapis.com/auth/cloud-platform"]
PUSH = "https://fcm.googleapis.com"
PASSWORD_LENGTH = 10
CLOCK_SKEW = 10             # seconds our clock may differ from Google's
RETRY_CERTS = 60            # seconds before an unknown key makes us ask Google again


class NotSignedIn(Exception):
    """The token is missing, wrong or expired."""


class FirebaseError(Exception):
    """Firebase could not do what was asked. Holds only Firebase's short error code."""


class DeadDevice(Exception):
    """This browser no longer accepts messages."""


@lru_cache(maxsize=1)
def settings():
    """The administrator key, from the server's environment or from a file on this computer."""
    text = config.FIREBASE_ADMIN_JSON
    if not text and config.FIREBASE_ADMIN_FILE.exists():
        text = config.FIREBASE_ADMIN_FILE.read_text(encoding="utf-8")
    if not text:
        raise FirebaseError("There is no Firebase administrator key")
    return json.loads(text)


# ---- Checking a sign-in ----

_certs = {"keys": {}, "until": 0.0, "asked": 0.0}
_certs_lock = threading.Lock()


def _get_certs(key_id):
    """Google's current public keys, kept for as long as Google says."""
    with _certs_lock:
        now = time.monotonic()
        unknown = key_id not in _certs["keys"] and now - _certs["asked"] > RETRY_CERTS
        if now >= _certs["until"] or unknown:
            try:
                response = httpx.get(CERTS_URL, timeout=10).raise_for_status()
            except httpx.HTTPError as error:
                raise FirebaseError("Google's sign-in keys could not be loaded") from error
            age = re.search(r"max-age=(\d+)", response.headers.get("cache-control", ""))
            _certs.update(keys=response.json(), asked=now, until=now + int(age[1] if age else 300))
        return _certs["keys"]


def check_token(token):
    """The Firebase ID of the person this token belongs to. Raises NotSignedIn."""
    project = settings()["project_id"]
    try:
        header = jwt.decode_header(token)
        if header.get("alg") != "RS256" or not isinstance(header.get("kid"), str):
            raise NotSignedIn
        certs = _get_certs(header["kid"])
        claims = jwt.decode(token, certs=certs, audience=project, clock_skew_in_seconds=CLOCK_SKEW)
    except (ValueError, TypeError, GoogleAuthError) as error:
        raise NotSignedIn from error
    uid = claims.get("sub")
    if (claims.get("iss") != f"https://securetoken.google.com/{project}"
            or not isinstance(uid, str) or not 0 < len(uid) <= 128
            or not isinstance(claims.get("auth_time"), (int, float))
            or claims["auth_time"] > time.time() + CLOCK_SKEW):
        raise NotSignedIn
    return uid


# ---- Managing accounts ----

@lru_cache(maxsize=1)
def _credentials():
    return service_account.Credentials.from_service_account_info(settings(), scopes=SCOPES)


_credentials_lock = threading.Lock()


def _access_token():
    with _credentials_lock:
        credentials = _credentials()
        if not credentials.valid:
            credentials.refresh(Request())
        return credentials.token


def call(method, path, body=None):
    """Ask Firebase as the administrator."""
    try:
        response = httpx.request(method, f"{API}/{path}", json=body, timeout=20,
                                 headers={"Authorization": f"Bearer {_access_token()}"})
    except (httpx.HTTPError, GoogleAuthError) as error:
        raise FirebaseError(type(error).__name__) from error
    if response.is_success:
        return response.json()
    try:
        code = str(response.json()["error"]["message"])
    except (ValueError, KeyError, TypeError):
        code = ""
    raise FirebaseError(re.match(r"[A-Z_]*", code)[0] or f"status {response.status_code}")


def _accounts(action, body):
    return call("POST", f"v1/projects/{settings()['project_id']}/accounts{action}", body)


def find_account(email):
    users = _accounts(":lookup", {"email": [email]}).get("users")
    return users[0]["localId"] if users else None


def create_account(email):
    """Create an account without a password and return its ID.

    If someone already signed up with this address, that account is deleted first: we
    cannot know who chose its password."""
    old = find_account(email)
    if old:
        delete_account(old)
    return _accounts("", {"email": email})["localId"]


def delete_account(uid):
    _accounts(":delete", {"localId": uid})


def set_disabled(uid, disabled):
    _accounts(":update", {"localId": uid, "disableUser": disabled})


def send_password_email(email):
    """Firebase sends a link for choosing a password."""
    _accounts(":sendOobCode", {"requestType": "PASSWORD_RESET", "email": email})


# ---- Push messages ----

def push(device, data, wait=3600):
    """Send a message to one browser. public/push-worker.js on the website shows it.

    wait is how many seconds it stays valid while the device is off."""
    try:
        response = httpx.post(
            f"{PUSH}/v1/projects/{settings()['project_id']}/messages:send", timeout=20,
            headers={"Authorization": f"Bearer {_access_token()}"},
            json={"message": {"fid": device, "data": data, "webpush": {
                "headers": {"TTL": str(wait), "Urgency": "high"}}}})
    except (httpx.HTTPError, GoogleAuthError) as error:
        raise FirebaseError(type(error).__name__) from error
    if response.is_success:
        return
    if response.status_code == 404 or "SENDER_ID_MISMATCH" in response.text:
        raise DeadDevice
    raise FirebaseError(f"status {response.status_code}")


def require_long_passwords():
    """For every password chosen from now on. Returns True if this changed something."""
    path = f"admin/v2/projects/{settings()['project_id']}/config"
    policy = call("GET", path).get("passwordPolicyConfig") or {}
    rules = (policy.get("passwordPolicyVersions") or [{}])[0].get("customStrengthOptions", {})
    if (policy.get("passwordPolicyEnforcementState") == "ENFORCE"
            and rules.get("minPasswordLength", 0) >= PASSWORD_LENGTH):
        return False
    call("PATCH", path + "?updateMask=passwordPolicyConfig", {"passwordPolicyConfig": {
        "passwordPolicyEnforcementState": "ENFORCE",
        "passwordPolicyVersions": [
            {"customStrengthOptions": {"minPasswordLength": PASSWORD_LENGTH}}]}})
    return True


def turn_off_sign_up():
    """Only administrators create accounts. Returns True if this changed something."""
    path = f"admin/v2/projects/{settings()['project_id']}/config"
    if call("GET", path).get("client", {}).get("permissions", {}).get("disabledUserSignup"):
        return False
    call("PATCH", path + "?updateMask=client.permissions.disabledUserSignup",
         {"client": {"permissions": {"disabledUserSignup": True}}})
    return True
