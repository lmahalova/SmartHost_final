"""Business logic + authorization for apartments (framework independent).

Authorization rules
-------------------
* Regular users only see / change apartments whose ownerId equals their user id.
* Administrators see / change everything.
* Design choice: when a regular user asks for ANOTHER user's apartment we answer
  404 Not Found (not 403), so the API does not even reveal that the id exists.
* 403 Forbidden is used when a regular user explicitly asks for another owner's
  data through the admin-only `ownerId` list filter.
"""
from .auth import User
from .errors import ApiError
from .store import ApartmentStore, public_view
from .validation import parse_json_body, validate_apartment, validate_list_params

store = ApartmentStore()


def _find_accessible(user: User, apt_id: str) -> dict:
    apt = store.get(apt_id)
    if apt is None or (not user.is_admin and apt["ownerId"] != user.id):
        # Same message for "missing" and "not yours" on purpose.
        raise ApiError("NOT_FOUND", f"Apartment '{apt_id}' was not found.")
    return apt


def _ensure_unique_title(owner_id: str, title: str, ignore_id: str = None) -> None:
    for other in store.all():
        if (other["ownerId"] == owner_id and other["id"] != ignore_id
                and other["title"].lower() == title.lower()):
            raise ApiError("CONFLICT",
                           f"An apartment titled '{title}' already exists for this owner.")


def list_apartments(user: User, query: dict):
    f = validate_list_params(query)
    if f["ownerId"] and not user.is_admin and f["ownerId"] != user.id:
        raise ApiError("FORBIDDEN", "Only administrators can filter by another owner's id.")

    items = store.all()
    if not user.is_admin:
        items = [a for a in items if a["ownerId"] == user.id]
    if f["ownerId"]:
        items = [a for a in items if a["ownerId"] == f["ownerId"]]
    if f["city"]:
        items = [a for a in items if a["city"].lower() == f["city"].lower()]
    if f["propertyType"]:
        items = [a for a in items if a["propertyType"] == f["propertyType"]]
    if f["minGuests"]:
        items = [a for a in items if a["guests"] >= f["minGuests"]]

    total = len(items)
    start = (f["page"] - 1) * f["perPage"]
    page_items = [public_view(a) for a in items[start:start + f["perPage"]]]
    meta = {"total": total, "page": f["page"], "perPage": f["perPage"]}
    return page_items, meta


def get_apartment(user: User, apt_id: str) -> dict:
    return public_view(_find_accessible(user, apt_id))


def create_apartment(user: User, raw_body: bytes) -> dict:
    clean = validate_apartment(parse_json_body(raw_body))
    _ensure_unique_title(user.id, clean["title"])
    return public_view(store.insert(user.id, clean))


def update_apartment(user: User, apt_id: str, raw_body: bytes) -> dict:
    apt = _find_accessible(user, apt_id)          # 404 before body validation
    clean = validate_apartment(parse_json_body(raw_body))
    _ensure_unique_title(apt["ownerId"], clean["title"], ignore_id=apt_id)
    return public_view(store.replace(apt_id, clean))


def delete_apartment(user: User, apt_id: str) -> None:
    _find_accessible(user, apt_id)
    store.delete(apt_id)
