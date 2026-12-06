"""User accounts: registration, password login and session tokens.

Accounts and hashed session tokens are persisted in SQLite.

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
import sqlite3
import time
from uuid import uuid4
from typing import Optional

from . import monitoring
from .errors import ApiError
from .database import connect_db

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
_DEMO_HASH = hash_password(DEMO_PASSWORD)  # computed once, used for initial demo seeding


def public_account(account: dict) -> dict:
    """The fields that may be returned to clients (never the password hash)."""
    return {k: account[k] for k in ("id", "name", "email", "role")}


SESSION_TTL_SECONDS = 7 * 24 * 60 * 60


def _account(row):
    if row is None:
        return None
    result = dict(row)
    result["passwordHash"] = result.pop("password_hash")
    return result


def seed_demo_accounts(conn):
    conn.executemany("INSERT OR IGNORE INTO users (id, name, email, role, password_hash) VALUES (?, ?, ?, ?, ?)",
                     [(id_, name, email, role, _DEMO_HASH) for id_, name, email, role in _DEMO])


class AccountStore:
    def get(self, account_id: str) -> Optional[dict]:
        with connect_db() as conn:
            return _account(conn.execute("SELECT * FROM users WHERE id = ?", (account_id,)).fetchone())

    def find_by_email(self, email: str) -> Optional[dict]:
        with connect_db() as conn:
            return _account(conn.execute("SELECT * FROM users WHERE email = ?", (email.strip().lower(),)).fetchone())

    def create(self, name: str, email: str, password: str, role: str) -> dict:
        account = {"id": f"usr_{uuid4().hex}", "name": name, "email": email.strip().lower(),
                   "role": role, "passwordHash": hash_password(password)}
        try:
            with connect_db() as conn:
                conn.execute("INSERT INTO users (id, name, email, role, password_hash) VALUES (?, ?, ?, ?, ?)",
                             tuple(account[k] for k in ("id", "name", "email", "role", "passwordHash")))
        except sqlite3.IntegrityError as exc:
            if self.find_by_email(email):
                raise ApiError("CONFLICT", "An account with this email already exists.") from exc
            raise
        return account

    def open_session(self, account_id: str) -> str:
        token = secrets.token_urlsafe(32)
        now = int(time.time())
        with connect_db() as conn:
            conn.execute("DELETE FROM sessions WHERE expires_at <= ?", (now,))
            conn.execute("INSERT INTO sessions VALUES (?, ?, ?)",
                         (hashlib.sha256(token.encode()).hexdigest(), account_id, now + SESSION_TTL_SECONDS))
        return token

    def account_for_token(self, token: str) -> Optional[dict]:
        with connect_db() as conn:
            return _account(conn.execute("""SELECT users.* FROM users JOIN sessions ON users.id = sessions.user_id
                WHERE token_hash = ? AND expires_at > ?""",
                (hashlib.sha256(token.encode()).hexdigest(), int(time.time()))).fetchone())

    def close_session(self, token: str) -> None:
        with connect_db() as conn:
            conn.execute("DELETE FROM sessions WHERE token_hash = ?", (hashlib.sha256(token.encode()).hexdigest(),))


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
        # Counted per account for the "possible password attack" alert (never with the email or password).
        monitoring.record_failed_login(account["id"] if account else None, clean["email"])
        raise ApiError("UNAUTHORIZED", "Invalid email or password.")
    return {"user": public_account(account), "token": accounts.open_session(account["id"])}


def logout(token: str) -> None:
    accounts.close_session(token)
