"""Business logic + authorization for apartments (framework independent).

Authorization rules
-------------------
* Hosts see and change (create / update / delete) only apartments whose ownerId
  equals their user id.
* Users (guests) may browse EVERY apartment, its price and its estimated price,
  but cannot create, update or delete anything (403 Forbidden) and cannot use
  the free-form price estimator.
* Administrators see / change everything.
* Design choice: when a host asks for ANOTHER host's apartment we answer
  404 Not Found (not 403), so the API does not even reveal that the id exists.
* 403 Forbidden is used when a host explicitly asks for another owner's data
  through the `ownerId` list filter, and for every write attempted by a guest.
"""
from . import ai_explanation, monitoring, pricing
from .auth import User
from .errors import ApiError
from .store import ApartmentStore, public_view
from .validation import parse_json_body, validate_apartment, validate_list_params

store = ApartmentStore()


def _sees_all(user: User) -> bool:
    return user.is_admin or user.is_guest


def _find_accessible(user: User, apt_id: str) -> dict:
    """An apartment the user may read: everything for admins and guests, own ones for hosts."""
    apt = store.get(apt_id)
    if apt is None or (not _sees_all(user) and apt["ownerId"] != user.id):
        # Same message for "missing" and "not yours" on purpose.
        raise ApiError("NOT_FOUND", f"Apartment '{apt_id}' was not found.")
    return apt


def _require_manager(user: User) -> None:
    if not user.can_manage_apartments:
        raise ApiError("FORBIDDEN", "Only hosts can create, edit or delete apartments. "
                                    "Your account is a user account, which can only view apartments.")


def _find_manageable(user: User, apt_id: str) -> dict:
    """An apartment the user may change: 403 for guests, 404 for other hosts' apartments."""
    _require_manager(user)
    return _find_accessible(user, apt_id)


def _ensure_unique_title(owner_id: str, title: str, ignore_id: str = None) -> None:
    for other in store.all():
        if (other["ownerId"] == owner_id and other["id"] != ignore_id
                and other["title"].lower() == title.lower()):
            raise ApiError("CONFLICT",
                           f"An apartment titled '{title}' already exists for this owner.")


def list_apartments(user: User, query: dict):
    f = validate_list_params(query)
    if f["ownerId"] and not _sees_all(user) and f["ownerId"] != user.id:
        raise ApiError("FORBIDDEN", "Hosts can only filter by their own owner id.")

    items = store.all()
    if not _sees_all(user):
        items = [a for a in items if a["ownerId"] == user.id]
    if f["ownerId"]:
        items = [a for a in items if a["ownerId"] == f["ownerId"]]
    if f["city"]:
        items = [a for a in items if a["city"].lower() == f["city"].lower()]
    if f["propertyType"]:
        items = [a for a in items if a["propertyType"] == f["propertyType"]]
    if f["roomType"]:
        items = [a for a in items if a["roomType"] == f["roomType"]]
    if f["minAccommodates"]:
        items = [a for a in items if a["accommodates"] >= f["minAccommodates"]]

    total = len(items)
    start = (f["page"] - 1) * f["perPage"]
    page_items = [public_view(a) for a in items[start:start + f["perPage"]]]
    meta = {"total": total, "page": f["page"], "perPage": f["perPage"]}
    return page_items, meta


def get_apartment(user: User, apt_id: str) -> dict:
    return public_view(_find_accessible(user, apt_id))


def create_apartment(user: User, raw_body: bytes) -> dict:
    _require_manager(user)                        # 403 for guests before body validation
    clean = validate_apartment(parse_json_body(raw_body))
    _ensure_unique_title(user.id, clean["title"])
    return public_view(store.insert(user.id, clean))


def update_apartment(user: User, apt_id: str, raw_body: bytes) -> dict:
    apt = _find_manageable(user, apt_id)          # 403 / 404 before body validation
    clean = validate_apartment(parse_json_body(raw_body))
    _ensure_unique_title(apt["ownerId"], clean["title"], ignore_id=apt_id)
    return public_view(store.replace(apt_id, clean))


def delete_apartment(user: User, apt_id: str) -> None:
    _find_manageable(user, apt_id)
    store.delete(apt_id)


# ------------------------------------------------------------ price estimates --
ESTIMATE_QUERY_PARAMS = ("season",)


def estimate_price(user: User, raw_body: bytes) -> dict:
    """Estimate a price for apartment details that are not (yet) saved.

    Used by the host's price estimator and what-if analysis. Guests view the
    estimates of existing apartments instead (estimate_apartment).
    """
    if not user.can_manage_apartments:
        raise ApiError("FORBIDDEN", "The price estimator is available to hosts only. "
                                    "Open an apartment to see its estimated price.")
    features = pricing.validate_estimate_input(parse_json_body(raw_body))
    with monitoring.tracked_prediction():      # counts successes / failures for the price-model alert
        result = pricing.estimate(features)
    return ai_explanation.add_ai_summary(result)   # FR-05: Gemini's wording when available


def estimate_apartment(user: User, apt_id: str, query: dict) -> dict:
    """Estimate the price of a saved apartment and compare it with the owner's price."""
    apt = _find_accessible(user, apt_id)          # same rules as GET /apartments/{id}
    unknown = [k for k in query if k not in ESTIMATE_QUERY_PARAMS]
    if unknown:
        raise ApiError("VALIDATION_ERROR", "The request contains invalid query parameters.",
                       details=[{"field": k, "message": "Unknown query parameter. Allowed: season."}
                                for k in unknown])
    features = {k: apt[k] for k in pricing.FEATURE_FIELDS}
    features["season"] = pricing.validate_season(query.get("season"))
    features["nightlyPrice"] = apt.get("nightlyPrice")
    with monitoring.tracked_prediction():
        result = pricing.estimate(features)
    ai_explanation.add_ai_summary(result)
    result["apartmentId"] = apt["id"]
    return result
