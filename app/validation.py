"""Request validation for apartments (body and query parameters).

Hand-written (instead of framework validation) so that every failure produces the
assignment's error envelope with a clear, per-field message.
"""
import json
from typing import Any, Optional

from .errors import ApiError

PROPERTY_TYPES = ("apartment", "studio", "house", "loft")
AMENITIES = ("wifi", "kitchen", "parking", "air_conditioning", "balcony",
             "washer", "tv", "pool", "elevator", "sea_view")

REQUIRED_FIELDS = ("title", "city", "propertyType", "guests", "bedrooms", "bathrooms")
OPTIONAL_FIELDS = ("amenities", "description", "nightlyPrice")
ALLOWED_FIELDS = REQUIRED_FIELDS + OPTIONAL_FIELDS
READ_ONLY_FIELDS = ("id", "ownerId", "createdAt", "updatedAt")

LIST_PARAMS = ("page", "perPage", "city", "propertyType", "minGuests", "ownerId")
MAX_PER_PAGE = 50

# Used for the Swagger UI (/docs) request body documentation.
APARTMENT_BODY_SCHEMA = {
    "type": "object",
    "required": list(REQUIRED_FIELDS),
    "additionalProperties": False,
    "properties": {
        "title": {"type": "string", "minLength": 3, "maxLength": 100, "example": "Sunny flat near Fountain Square"},
        "city": {"type": "string", "minLength": 2, "maxLength": 60, "example": "Baku"},
        "propertyType": {"type": "string", "enum": list(PROPERTY_TYPES)},
        "guests": {"type": "integer", "minimum": 1, "maximum": 16, "example": 4},
        "bedrooms": {"type": "integer", "minimum": 0, "maximum": 10, "example": 2},
        "bathrooms": {"type": "integer", "minimum": 1, "maximum": 10, "example": 1},
        "amenities": {"type": "array", "items": {"type": "string", "enum": list(AMENITIES)}},
        "description": {"type": "string", "maxLength": 500},
        "nightlyPrice": {"type": "number", "minimum": 1, "maximum": 10000, "nullable": True,
                         "description": "Owner's current nightly price in USD."},
    },
}


def parse_json_body(raw: bytes) -> dict:
    """Parse the request body; it must be a non-empty JSON object."""
    if raw is None or not raw.strip():
        raise ApiError("INVALID_JSON", "Request body is required and must be a JSON object.")
    try:
        data = json.loads(raw)
    except (ValueError, UnicodeDecodeError):
        raise ApiError("INVALID_JSON", "Request body is not valid JSON.")
    if not isinstance(data, dict):
        raise ApiError("INVALID_JSON", "Request body must be a JSON object, not an array or a single value.")
    return data


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)  # bool is an int in Python


def _is_number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def validate_apartment(body: dict) -> dict:
    """Validate a full apartment payload (used for POST and PUT).

    Returns the cleaned payload (strings trimmed, defaults filled in) or raises
    ApiError(VALIDATION_ERROR) listing every problem found.
    """
    errors = []

    def err(field, message):
        errors.append({"field": field, "message": message})

    # unknown / read-only fields
    for key in body:
        if key in READ_ONLY_FIELDS:
            err(key, "This field is read-only and cannot be set by the client.")
        elif key not in ALLOWED_FIELDS:
            err(key, "Unknown field. Allowed fields: " + ", ".join(ALLOWED_FIELDS) + ".")

    clean: dict = {}

    def string_field(name, label, min_len, max_len, required=True):
        if name not in body or body[name] is None:
            if required:
                err(name, f"{label} is required and must contain at least {min_len} characters.")
            return
        v = body[name]
        if not isinstance(v, str):
            err(name, f"{label} must be a string.")
            return
        v = v.strip()
        if len(v) < min_len:
            err(name, f"{label} is required and must contain at least {min_len} characters." if required
                else f"{label} must contain at least {min_len} characters.")
        elif len(v) > max_len:
            err(name, f"{label} must contain at most {max_len} characters.")
        else:
            clean[name] = v

    def int_field(name, label, lo, hi):
        if name not in body or body[name] is None:
            err(name, f"{label} is required and must be an integer between {lo} and {hi}.")
            return
        v = body[name]
        if not _is_int(v):
            err(name, f"{label} must be an integer.")
        elif not lo <= v <= hi:
            err(name, f"{label} must be between {lo} and {hi}.")
        else:
            clean[name] = v

    string_field("title", "Title", 3, 100)
    string_field("city", "City", 2, 60)

    # propertyType
    if body.get("propertyType") is None:
        err("propertyType", "Property type is required and must be one of: " + ", ".join(PROPERTY_TYPES) + ".")
    elif body["propertyType"] not in PROPERTY_TYPES or not isinstance(body["propertyType"], str):
        err("propertyType", "Property type must be one of: " + ", ".join(PROPERTY_TYPES) + ".")
    else:
        clean["propertyType"] = body["propertyType"]

    int_field("guests", "Guests", 1, 16)
    int_field("bedrooms", "Bedrooms", 0, 10)
    int_field("bathrooms", "Bathrooms", 1, 10)

    # amenities (optional)
    amenities = body.get("amenities", [])
    if amenities is None:
        amenities = []
    if not isinstance(amenities, list):
        err("amenities", "Amenities must be an array of strings.")
    else:
        bad = [a for a in amenities if not isinstance(a, str) or a not in AMENITIES]
        if bad:
            err("amenities", "Unsupported amenities: " + ", ".join(map(str, bad))
                + ". Allowed: " + ", ".join(AMENITIES) + ".")
        else:
            clean["amenities"] = list(dict.fromkeys(amenities))  # drop duplicates, keep order

    # description (optional)
    if body.get("description") is None:
        clean["description"] = None
    else:
        string_field("description", "Description", 0, 500, required=False)

    # nightlyPrice (optional)
    price = body.get("nightlyPrice")
    if price is None:
        clean["nightlyPrice"] = None
    elif not _is_number(price):
        err("nightlyPrice", "Nightly price must be a number.")
    elif not 1 <= price <= 10000:
        err("nightlyPrice", "Nightly price must be between 1 and 10000.")
    else:
        clean["nightlyPrice"] = round(float(price), 2)

    if errors:
        raise ApiError("VALIDATION_ERROR", "The request contains invalid or missing fields.", details=errors)
    return clean


def validate_list_params(params: dict) -> dict:
    """Validate query parameters of GET /apartments. Returns typed filters."""
    errors = []

    def err(field, message):
        errors.append({"field": field, "message": message})

    for key in params:
        if key not in LIST_PARAMS:
            err(key, "Unknown query parameter. Allowed: " + ", ".join(LIST_PARAMS) + ".")

    def int_param(name, default, lo, hi):
        if name not in params:
            return default
        raw = params[name]
        try:
            v = int(raw)
        except (TypeError, ValueError):
            err(name, f"{name} must be an integer.")
            return default
        if not lo <= v <= hi:
            err(name, f"{name} must be between {lo} and {hi}.")
            return default
        return v

    out = {
        "page": int_param("page", 1, 1, 1_000_000),
        "perPage": int_param("perPage", 10, 1, MAX_PER_PAGE),
        "minGuests": int_param("minGuests", None, 1, 16),
        "city": None,
        "propertyType": None,
        "ownerId": None,
    }

    if "city" in params:
        if not params["city"].strip():
            err("city", "city must not be empty.")
        else:
            out["city"] = params["city"].strip()
    if "propertyType" in params:
        if params["propertyType"] not in PROPERTY_TYPES:
            err("propertyType", "propertyType must be one of: " + ", ".join(PROPERTY_TYPES) + ".")
        else:
            out["propertyType"] = params["propertyType"]
    if "ownerId" in params:
        if not params["ownerId"].strip():
            err("ownerId", "ownerId must not be empty.")
        else:
            out["ownerId"] = params["ownerId"].strip()

    if errors:
        raise ApiError("VALIDATION_ERROR", "The request contains invalid query parameters.", details=errors)
    return out
