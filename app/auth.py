"""Authentication: turns an `Authorization: Bearer <token>` header into a User.

Two kinds of tokens are accepted:
* session tokens returned by POST /auth/register and POST /auth/login (see accounts.py);
* the predefined Assignment 2 demo tokens below, so the Postman collection and
  scripted tests keep working without logging in first.
"""
from dataclasses import dataclass
from typing import Optional

from .accounts import accounts
from .errors import ApiError


@dataclass(frozen=True)
class User:
    id: str
    name: str
    role: str  # "host", "user" (guest) or "admin"
    email: Optional[str] = None

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"

    @property
    def is_host(self) -> bool:
        return self.role == "host"

    @property
    def is_guest(self) -> bool:
        """A regular user: may browse every apartment but not change anything."""
        return self.role == "user"

    @property
    def can_manage_apartments(self) -> bool:
        return self.is_host or self.is_admin


# Predefined demo tokens -> account ids (accounts.py)
DEMO_TOKENS = {
    "user-a-token": "user-a",   # Host A
    "user-b-token": "user-b",   # Host B
    "admin-token": "admin",
    "guest-token": "guest-1",   # Demo Guest (role "user")
}

_WWW = {"WWW-Authenticate": "Bearer"}


def _to_user(account: dict) -> User:
    return User(id=account["id"], name=account["name"], role=account["role"], email=account["email"])


def bearer_token(authorization_header: Optional[str]) -> str:
    """Extract the token from the header or raise 401."""
    if not authorization_header or not authorization_header.strip():
        raise ApiError("UNAUTHORIZED",
                       "Authentication required. Send the header 'Authorization: Bearer <token>'.",
                       headers=_WWW)
    parts = authorization_header.split()
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise ApiError("UNAUTHORIZED",
                       "Malformed Authorization header. Expected 'Authorization: Bearer <token>'.",
                       headers=_WWW)
    return parts[1]


def authenticate(authorization_header: Optional[str]) -> User:
    """Return the user for an `Authorization: Bearer <token>` header or raise 401."""
    token = bearer_token(authorization_header)
    account_id = DEMO_TOKENS.get(token)
    account = accounts.get(account_id) if account_id else accounts.account_for_token(token)
    if account is None:
        raise ApiError("UNAUTHORIZED", "The token is invalid or has expired. Please log in again.",
                       headers=_WWW)
    return _to_user(account)
