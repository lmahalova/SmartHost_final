"""User accounts: registration, password login and session tokens.

Accounts and sessions live in memory (like the apartments) and reset when the
server restarts; they move to PostgreSQL together with the rest of the data.

Roles
-----
* "host"  - owns apartments and manages them (create / read / update / delete).
* "user"  - a guest: browses all apartments, their prices and estimated prices; cannot change anything.
* "admin" - manages everything; cannot be created through registration.

Passwords are never stored in plain text: each one is hashed with PBKDF2-SHA256
and a random salt (Python standard library, no extra dependency).
"""
import hashlib
import hmac
import re
import secrets
from typing import Optional

from .errors import ApiError

SELF_REGISTER_ROLES = ("host", "user")
PBKDF2_ITERATIONS = 120_000
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
REGISTER_FIELDS = ("name", "email", "password", "role")
LOGIN_FIELDS = ("email", "password")


# ------------------------------------------------------------------ hashing --
def hash_password(password: str, salt: Optional[bytes] = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, iterations, salt_hex, digest_hex = stored.split("$")
        digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"),
                                     bytes.fromhex(salt_hex), int(iterations))
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(digest.hex(), digest_hex)


# ------------------------------------------------------------- demo accounts --
# The ids match the owners of the seeded apartments (store.py) and the
# predefined Assignment 2 tokens in auth.py. Demo password for all: demo1234
DEMO_PASSWORD = "demo1234"
_DEMO = [
    ("user-a", "Host A", "host.a@smarthost.test", "host"),
    ("user-b", "Host B", "host.b@smarthost.test", "host"),
    ("admin", "Administrator", "admin@smarthost.test", "admin"),
    ("guest-1", "Demo Guest", "guest@smarthost.test", "user"),
]
_DEMO_HASH = hash_password(DEMO_PASSWORD)  # computed once, reused on every reset


def public_account(account: dict) -> dict:
    """The fields that may be returned to clients (never the password hash)."""
    return {k: account[k] for k in ("id", "name", "email", "role")}


class AccountStore:
    def __init__(self):
        self.reset()

    def reset(self):
        self._by_id = {}
        self._sessions = {}  # token -> account id
        self._next_number = 1001
        for id_, name, email, role in _DEMO:
            self._by_id[id_] = {"id": id_, "name": name, "email": email, "role": role,
                                "passwordHash": _DEMO_HASH}

    def get(self, account_id: str) -> Optional[dict]:
        return self._by_id.get(account_id)

    def find_by_email(self, email: str) -> Optional[dict]:
        email = email.strip().lower()
        return next((a for a in self._by_id.values() if a["email"] == email), None)

    def create(self, name: str, email: str, password: str, role: str) -> dict:
        account_id = f"usr_{self._next_number}"
        self._next_number += 1
        account = {"id": account_id, "name": name, "email": email.lower(), "role": role,
                   "passwordHash": hash_password(password)}
        self._by_id[account_id] = account
        return account

    def open_session(self, account_id: str) -> str:
        token = secrets.token_urlsafe(32)
        self._sessions[token] = account_id
        return token

    def account_for_token(self, token: str) -> Optional[dict]:
        account_id = self._sessions.get(token)
        return self._by_id.get(account_id) if account_id else None

    def close_session(self, token: str) -> None:
        self._sessions.pop(token, None)


accounts = AccountStore()


# --------------------------------------------------------------- validation --
def _check_fields(body: dict, allowed: tuple, err) -> None:
    for key in body:
        if key not in allowed:
            err(key, "Unknown field. Allowed fields: " + ", ".join(allowed) + ".")


def validate_registration(body: dict) -> dict:
    errors = []

    def err(field, message):
        errors.append({"field": field, "message": message})

    _check_fields(body, REGISTER_FIELDS, err)
    clean = {}

    name = body.get("name")
    if not isinstance(name, str) or not 2 <= len(name.strip()) <= 60:
        err("name", "Name is required and must contain 2 to 60 characters.")
    else:
        clean["name"] = name.strip()

    email = body.get("email")
    if not isinstance(email, str) or not EMAIL_RE.match(email.strip()) or len(email.strip()) > 120:
        err("email", "A valid email address is required.")
    else:
        clean["email"] = email.strip().lower()

    password = body.get("password")
    if not isinstance(password, str) or not 8 <= len(password) <= 128:
        err("password", "Password is required and must contain 8 to 128 characters.")
    elif password.isalpha() or password.isdigit():
        err("password", "Password must contain both letters and numbers.")
    else:
        clean["password"] = password

    role = body.get("role")
    if role not in SELF_REGISTER_ROLES:
        err("role", "Role is required and must be one of: " + ", ".join(SELF_REGISTER_ROLES) + ".")
    else:
        clean["role"] = role

    if errors:
        raise ApiError("VALIDATION_ERROR", "The request contains invalid or missing fields.", details=errors)
    return clean


def validate_login(body: dict) -> dict:
    errors = []

    def err(field, message):
        errors.append({"field": field, "message": message})

    _check_fields(body, LOGIN_FIELDS, err)
    for field in LOGIN_FIELDS:
        if not isinstance(body.get(field), str) or not body[field].strip():
            err(field, f"{field.capitalize()} is required.")
    if errors:
        raise ApiError("VALIDATION_ERROR", "The request contains invalid or missing fields.", details=errors)
    return {"email": body["email"].strip().lower(), "password": body["password"]}


# --------------------------------------------------------------- operations --
def register(body: dict) -> dict:
    clean = validate_registration(body)
    if accounts.find_by_email(clean["email"]):
        raise ApiError("CONFLICT", "An account with this email already exists.")
    account = accounts.create(clean["name"], clean["email"], clean["password"], clean["role"])
    return {"user": public_account(account), "token": accounts.open_session(account["id"])}


def login(body: dict) -> dict:
    clean = validate_login(body)
    account = accounts.find_by_email(clean["email"])
    # Same message for "unknown email" and "wrong password" so emails cannot be probed.
    if account is None or not verify_password(clean["password"], account["passwordHash"]):
        raise ApiError("UNAUTHORIZED", "Invalid email or password.")
    return {"user": public_account(account), "token": accounts.open_session(account["id"])}


def logout(token: str) -> None:
    accounts.close_session(token)
