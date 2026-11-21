"""Mock authentication: predefined tokens -> users (no passwords, no login)."""
from dataclasses import dataclass
from typing import Optional

from .errors import ApiError


@dataclass(frozen=True)
class User:
    id: str
    name: str
    role: str  # "user" or "admin"

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"


USERS_BY_TOKEN = {
    "user-a-token": User(id="user-a", name="Regular user A", role="user"),
    "user-b-token": User(id="user-b", name="Regular user B", role="user"),
    "admin-token": User(id="admin", name="Administrator", role="admin"),
}

_WWW = {"WWW-Authenticate": "Bearer"}


def authenticate(authorization_header: Optional[str]) -> User:
    """Return the user for an `Authorization: Bearer <token>` header or raise 401."""
    if not authorization_header or not authorization_header.strip():
        raise ApiError("UNAUTHORIZED",
                       "Authentication required. Send the header 'Authorization: Bearer <token>'.",
                       headers=_WWW)
    parts = authorization_header.split()
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise ApiError("UNAUTHORIZED",
                       "Malformed Authorization header. Expected 'Authorization: Bearer <token>'.",
                       headers=_WWW)
    user = USERS_BY_TOKEN.get(parts[1])
    if user is None:
        raise ApiError("UNAUTHORIZED", "The token is invalid.", headers=_WWW)
    return user
