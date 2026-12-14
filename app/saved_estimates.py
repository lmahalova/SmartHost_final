"""Saved price estimates: a host keeps the estimates they want to come back to (table price_estimates).

The live estimator (POST /estimates) is called on every change in the form, so it saves nothing. A host
saves an estimate on purpose with POST /saved-estimates; the server calculates the price again from the
inputs, so a saved price always comes from the model and never from the browser.

Authorization follows the apartment rules: guests get 403, hosts see and delete only their own saved
estimates (someone else's answers 404, like apartments), and admins see and delete all of them.
"""
import json

from . import monitoring, pricing
from .auth import User
from .database import connect_db
from .errors import ApiError
from .service import _find_manageable
from .validation import parse_json_body

_COLUMNS = "id, user_id, apartment_id, input_json, estimated_price, lower_bound, upper_bound, currency, " \
           "model_version, created_at"


def _require_host(user: User) -> None:
    if not user.can_manage_apartments:
        raise ApiError("FORBIDDEN", "Saving estimates is available to hosts only.")


def _view(row) -> dict:
    data = json.loads(row["input_json"])
    return {
        "id": row["id"],
        "userId": row["user_id"],
        "apartmentId": row["apartment_id"],
        "input": data["input"],
        "season": data["season"],
        "estimatedPrice": row["estimated_price"],
        "priceRange": {"min": row["lower_bound"], "max": row["upper_bound"]},
        "currency": row["currency"],
        "modelVersion": row["model_version"],
        "createdAt": row["created_at"].replace(" ", "T") + ("" if row["created_at"].endswith("Z") else "Z"),
    }


def save_estimate(user: User, raw_body: bytes) -> dict:
    """Calculate the estimate for the given details and store it. Body: estimate fields + optional apartmentId."""
    _require_host(user)
    body = parse_json_body(raw_body)
    apartment_id = body.pop("apartmentId", None)
    if apartment_id is not None:
        if not isinstance(apartment_id, str):
            raise ApiError("VALIDATION_ERROR", "The request contains invalid or missing fields.",
                           details=[{"field": "apartmentId", "message": "apartmentId must be a string."}])
        _find_manageable(user, apartment_id)          # 404 if it is not the host's apartment
    features = pricing.validate_estimate_input(body)
    with monitoring.tracked_prediction():
        result = pricing.estimate(features)

    snapshot = {"input": result["input"], "season": result["season"]}
    with connect_db() as conn:
        cur = conn.execute(
            "INSERT INTO price_estimates (user_id, apartment_id, input_json, estimated_price, lower_bound, "
            "upper_bound, currency, model_version) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (user.id, apartment_id, json.dumps(snapshot, ensure_ascii=False), result["estimatedPrice"],
             result["priceRange"]["min"], result["priceRange"]["max"], result["currency"],
             result["model"]["name"]))
        row = conn.execute(f"SELECT {_COLUMNS} FROM price_estimates WHERE id = ?", (cur.lastrowid,)).fetchone()
    return _view(row)


def list_saved(user: User) -> list:
    """The user's saved estimates, newest first (all of them for admins)."""
    _require_host(user)
    sql = f"SELECT {_COLUMNS} FROM price_estimates"
    args = ()
    if not user.is_admin:
        sql += " WHERE user_id = ?"
        args = (user.id,)
    with connect_db() as conn:
        return [_view(r) for r in conn.execute(sql + " ORDER BY id DESC", args)]


def _find(user: User, estimate_id: str):
    if not estimate_id.isdigit():
        raise ApiError("NOT_FOUND", f"Saved estimate '{estimate_id}' was not found.")
    with connect_db() as conn:
        row = conn.execute(f"SELECT {_COLUMNS} FROM price_estimates WHERE id = ?", (estimate_id,)).fetchone()
    if row is None or (not user.is_admin and row["user_id"] != user.id):
        raise ApiError("NOT_FOUND", f"Saved estimate '{estimate_id}' was not found.")
    return row


def get_saved(user: User, estimate_id: str) -> dict:
    _require_host(user)
    return _view(_find(user, estimate_id))


def delete_saved(user: User, estimate_id: str) -> None:
    _require_host(user)
    row = _find(user, estimate_id)
    with connect_db() as conn:
        conn.execute("DELETE FROM price_estimates WHERE id = ?", (row["id"],))
