"""Request validation for apartments (body and query parameters).

Hand-written (instead of framework validation) so that every failure produces the
assignment's error envelope with a clear, per-field message.

The listing features (city, property type, room type, rooms, amenities, ...) follow
the columns of the Kaggle Airbnb dataset used to train the price model; see
app/dataset_schema.py. `validate_features` checks them and is shared by the
apartment endpoints and the price-estimate endpoint.
"""
import json
from typing import Any

from .dataset_schema import (AMENITIES, FEATURE_COLUMNS, FEATURE_DEFAULTS, PROPERTY_TYPES,
                             REQUIRED_FEATURES, ROOM_TYPES)
from .errors import ApiError

FEATURE_FIELDS = tuple(FEATURE_COLUMNS)
REQUIRED_FIELDS = ("title",) + REQUIRED_FEATURES
OPTIONAL_FIELDS = tuple(f for f in FEATURE_FIELDS if f not in REQUIRED_FEATURES) + ("description", "nightlyPrice")
ALLOWED_FIELDS = REQUIRED_FIELDS + OPTIONAL_FIELDS
READ_ONLY_FIELDS = ("id", "ownerId", "createdAt", "updatedAt")

LIST_PARAMS = ("page", "perPage", "city", "propertyType", "roomType", "minAccommodates", "ownerId")
MAX_PER_PAGE = 50

# Used for the Swagger UI (/docs) request body documentation.
FEATURE_PROPERTIES = {
    "city": {"type": "string", "minLength": 2, "maxLength": 60, "example": "London",
             "description": "Dataset column: city"},
    "propertyType": {"type": "string", "enum": list(PROPERTY_TYPES), "example": "Entire rental unit",
                     "description": "Dataset column: property_type"},
    "roomType": {"type": "string", "enum": list(ROOM_TYPES), "example": "Entire home/apt",
                 "description": "Dataset column: room_type"},
    "accommodates": {"type": "integer", "minimum": 1, "maximum": 16, "example": 4,
                     "description": "Dataset column: accommodates (number of guests)"},
    "bedrooms": {"type": "integer", "minimum": 0, "maximum": 50, "example": 2,
                 "description": "Dataset column: bedrooms"},
    "beds": {"type": "integer", "minimum": 0, "maximum": 121, "example": 2,
             "description": "Dataset column: beds"},
    "bathrooms": {"type": "number", "minimum": 0, "maximum": 50, "multipleOf": 0.5, "example": 1.5,
                  "description": "Dataset column: bathrooms (half baths allowed)"},
    "amenities": {"type": "array", "items": {"type": "string", "enum": list(AMENITIES)},
                  "description": "Dataset column: amenities"},
    "hostIsSuperhost": {"type": "boolean", "nullable": True, "default": False, "description": "Dataset column: host_is_superhost"},
    "numberOfReviews": {"type": "integer", "minimum": 0, "maximum": 100000, "default": 0,
                        "description": "Dataset column: number_of_reviews"},
    "reviewScoresRating": {"type": "number", "minimum": 0, "maximum": 5, "nullable": True,
                           "description": "Dataset column: review_scores_rating (0-5)"},
    "latitude": {"type": "number", "minimum": -90, "maximum": 90, "nullable": True,
                 "description": "Dataset column: latitude"},
    "longitude": {"type": "number", "minimum": -180, "maximum": 180, "nullable": True,
                  "description": "Dataset column: longitude"},
}
APARTMENT_BODY_SCHEMA = {
    "type": "object",
    "required": list(REQUIRED_FIELDS),
    "additionalProperties": False,
    "properties": {
        "title": {"type": "string", "minLength": 3, "maxLength": 100, "example": "Sunny flat near Fountain Square",
                  "description": "Dataset column: name"},
        **FEATURE_PROPERTIES,
        "description": {"type": "string", "maxLength": 500},
        "nightlyPrice": {"type": "number", "minimum": 1, "maximum": 10000, "nullable": True,
                         "description": "Owner's current nightly price in USD (dataset column: price)."},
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


def validate_features(body: dict, err, clean: dict) -> None:
    """Validate the dataset feature fields of `body`.

    Appends problems through `err(field, message)` and writes valid, normalised
    values (with defaults for optional features) into `clean`.
    """
    # city
    city = body.get("city")
    if city is None:
        err("city", "City is required and must contain at least 2 characters.")
    elif not isinstance(city, str):
        err("city", "City must be a string.")
    elif len(city.strip()) < 2:
        err("city", "City is required and must contain at least 2 characters.")
    elif len(city.strip()) > 60:
        err("city", "City must contain at most 60 characters.")
    else:
        clean["city"] = city.strip()

    # categorical columns
    for name, label, allowed in (("propertyType", "Property type", PROPERTY_TYPES),
                                 ("roomType", "Room type", ROOM_TYPES)):
        v = body.get(name)
        if v is None:
            err(name, f"{label} is required and must be one of: " + ", ".join(allowed) + ".")
        elif not isinstance(v, str) or v not in allowed:
            err(name, f"{label} must be one of: " + ", ".join(allowed) + ".")
        else:
            clean[name] = v

    # integer columns
    for name, label, lo, hi in (("accommodates", "Accommodates", 1, 16), ("bedrooms", "Bedrooms", 0, 50),
                                ("beds", "Beds", 0, 121)):
        v = body.get(name)
        if v is None:
            err(name, f"{label} is required and must be an integer between {lo} and {hi}.")
        elif not _is_int(v):
            err(name, f"{label} must be an integer.")
        elif not lo <= v <= hi:
            err(name, f"{label} must be between {lo} and {hi}.")
        else:
            clean[name] = v

    # bathrooms: the dataset has half bathrooms (e.g. 1.5)
    v = body.get("bathrooms")
    if v is None:
        err("bathrooms", "Bathrooms is required and must be a number between 0 and 50.")
    elif not _is_number(v):
        err("bathrooms", "Bathrooms must be a number.")
    elif not 0 <= v <= 50:
        err("bathrooms", "Bathrooms must be between 0 and 50.")
    elif (v * 2) != int(v * 2):
        err("bathrooms", "Bathrooms must be a whole or half number (e.g. 1 or 1.5).")
    else:
        clean["bathrooms"] = float(v)

    # amenities (optional)
    amenities = body.get("amenities")
    if amenities is None:
        clean["amenities"] = []
    elif not isinstance(amenities, list):
        err("amenities", "Amenities must be an array of strings.")
    else:
        bad = [a for a in amenities if not isinstance(a, str) or a not in AMENITIES]
        if bad:
            err("amenities", "Unsupported amenities: " + ", ".join(map(str, bad))
                + ". Allowed: " + ", ".join(AMENITIES) + ".")
        else:
            clean["amenities"] = list(dict.fromkeys(amenities))  # drop duplicates, keep order

    # host_is_superhost (optional)
    v = body.get("hostIsSuperhost")
    if v is None:
        clean["hostIsSuperhost"] = body.get("hostIsSuperhost", FEATURE_DEFAULTS["hostIsSuperhost"])
    elif not isinstance(v, bool):
        err("hostIsSuperhost", "hostIsSuperhost must be true or false.")
    else:
        clean["hostIsSuperhost"] = v

    # number_of_reviews (optional)
    v = body.get("numberOfReviews")
    if v is None:
        clean["numberOfReviews"] = FEATURE_DEFAULTS["numberOfReviews"]
    elif not _is_int(v):
        err("numberOfReviews", "Number of reviews must be an integer.")
    elif not 0 <= v <= 100000:
        err("numberOfReviews", "Number of reviews must be between 0 and 100000.")
    else:
        clean["numberOfReviews"] = v

    # optional numeric columns that may be null
    for name, label, lo, hi in (("reviewScoresRating", "Review score rating", 0, 5),
                                ("latitude", "Latitude", -90, 90), ("longitude", "Longitude", -180, 180)):
        v = body.get(name)
        if v is None:
            clean[name] = None
        elif not _is_number(v):
            err(name, f"{label} must be a number.")
        elif not lo <= v <= hi:
            err(name, f"{label} must be between {lo} and {hi}.")
        else:
            clean[name] = round(float(v), 6 if name in ("latitude", "longitude") else 2)

    if (body.get("latitude") is None) != (body.get("longitude") is None):
        err("latitude" if body.get("latitude") is None else "longitude",
            "Latitude and longitude must be sent together.")


def validate_nightly_price(body: dict, err, clean: dict) -> None:
    price = body.get("nightlyPrice")
    if price is None:
        clean["nightlyPrice"] = None
    elif not _is_number(price):
        err("nightlyPrice", "Nightly price must be a number.")
    elif not 1 <= price <= 10000:
        err("nightlyPrice", "Nightly price must be between 1 and 10000.")
    else:
        clean["nightlyPrice"] = round(float(price), 2)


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

    # title
    title = body.get("title")
    if title is None:
        err("title", "Title is required and must contain at least 3 characters.")
    elif not isinstance(title, str):
        err("title", "Title must be a string.")
    elif len(title.strip()) < 3:
        err("title", "Title is required and must contain at least 3 characters.")
    elif len(title.strip()) > 100:
        err("title", "Title must contain at most 100 characters.")
    else:
        clean["title"] = title.strip()

    validate_features(body, err, clean)

    # description (optional)
    desc = body.get("description")
    if desc is None:
        clean["description"] = None
    elif not isinstance(desc, str):
        err("description", "Description must be a string.")
    elif len(desc.strip()) > 500:
        err("description", "Description must contain at most 500 characters.")
    else:
        clean["description"] = desc.strip() or None

    validate_nightly_price(body, err, clean)

    if errors:
        raise ApiError("VALIDATION_ERROR", "The request contains invalid or missing fields.", details=errors)
    # keep a stable field order in responses
    order = ("title",) + FEATURE_FIELDS + ("description", "nightlyPrice")
    return {k: clean[k] for k in order}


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
        "minAccommodates": int_param("minAccommodates", None, 1, 16),
        "city": None,
        "propertyType": None,
        "roomType": None,
        "ownerId": None,
    }

    if "city" in params:
        if not params["city"].strip():
            err("city", "city must not be empty.")
        else:
            out["city"] = params["city"].strip()
    for name, allowed in (("propertyType", PROPERTY_TYPES), ("roomType", ROOM_TYPES)):
        if name in params:
            if params[name] not in allowed:
                err(name, f"{name} must be one of: " + ", ".join(allowed) + ".")
            else:
                out[name] = params[name]
    if "ownerId" in params:
        if not params["ownerId"].strip():
            err("ownerId", "ownerId must not be empty.")
        else:
            out["ownerId"] = params["ownerId"].strip()

    if errors:
        raise ApiError("VALIDATION_ERROR", "The request contains invalid query parameters.", details=errors)
    return out
