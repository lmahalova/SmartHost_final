"""ML nightly-price estimator (FR-03, FR-04, FR-06, FR-07).

The input features are the columns of the Kaggle "Airbnb Rental Price
Prediction" dataset (see app/dataset_schema.py). SmartHost uses trained LightGBM for price predictions and retains the
following historical comparables approach for indicative price ranges:

1. A simple additive model assigns a value to every feature (location, room
   type, property type, rooms, capacity, amenities, host and review signals).
   These values are used only for comparable spread.
2. The K most similar market listings are selected (comparable listings).
3. Each comparable's real price is adjusted for the feature differences between
   it and the requested apartment to estimate local price dispersion.
4. A provisional season multiplier is applied to the ML prediction, with a
   price range derived from how much the adjusted comparables disagree.

Everything here is framework independent. `estimate()` takes validated features
and returns a plain dict; `result["modelInput"]` is the same listing as a
dataset row, and the API response structure remains unchanged.
"""
import math
from typing import Optional

from .dataset_schema import AMENITIES, CITIES, PROPERTY_TYPES, PROPERTY_TYPES_BY_ROOM, ROOM_TYPES, to_dataset_row
from .errors import ApiError
from .market_data import market_candidates
from .validation import FEATURE_FIELDS, validate_features, validate_nightly_price

CURRENCY = "UNVERIFIED"
COMPARABLE_COUNT = 5

# ------------------------------------------------------- model coefficients --
UNKNOWN_CITY_BASE = 30.0
ROOM_TYPE_ADJUSTMENT = {"Entire home/apt": 0.0, "Private room": -15.0,
                        "Shared room": -25.0, "Hotel room": -5.0}
PROPERTY_TYPE_ADJUSTMENT = {
    "Entire rental unit": 0.0, "Entire home": 8.0, "Entire condo": 4.0, "Entire serviced apartment": 6.0,
    "Entire loft": 8.0, "Entire townhouse": 8.0, "Entire guest suite": -2.0, "Entire guesthouse": 2.0,
    "Entire villa": 25.0, "Entire cottage": 6.0,
    "Private room in rental unit": 0.0, "Private room in home": 2.0, "Private room in condo": 2.0,
    "Private room in bed and breakfast": 4.0,
    "Shared room in rental unit": 0.0, "Shared room in hostel": -4.0,
    "Room in hotel": 0.0, "Room in boutique hotel": 6.0, "Room in aparthotel": 3.0,
}
PER_BEDROOM = 12.0
PER_EXTRA_BATHROOM = 7.0         # every bathroom after the first (half baths count half)
PER_EXTRA_GUEST = 3.0            # every guest after the second
PER_EXTRA_BED = 2.0              # beds beyond one per bedroom
SUPERHOST_PREMIUM = 4.0
RATING_PER_POINT = 12.0          # relative to an average rating of 4.5
AVERAGE_RATING = 4.5
AMENITY_PREMIUM = {
    "Wifi": 2.0, "Kitchen": 4.0, "Air conditioning": 5.0, "Heating": 2.0, "Washer": 3.0, "Dryer": 2.0,
    "TV": 2.0, "Free parking on premises": 4.0, "Pool": 22.0, "Hot tub": 12.0, "Elevator": 2.0,
    "Gym": 6.0, "Dedicated workspace": 3.0, "Self check-in": 2.0, "Patio or balcony": 3.0,
    "Waterfront": 15.0,
}
SEASONS = {"low": 0.85, "mid": 1.0, "high": 1.2}
DEFAULT_SEASON = "mid"

ESTIMATE_FIELDS = FEATURE_FIELDS + ("season", "nightlyPrice")


# --------------------------------------------------------------- validation --
def _canonical_city(city: str) -> Optional[str]:
    for known in CITIES:
        if known.lower() == city.lower():
            return known
    return None


def validate_season(value) -> str:
    if value is None:
        return DEFAULT_SEASON
    if not isinstance(value, str) or value not in SEASONS:
        raise ApiError("VALIDATION_ERROR", "The request contains invalid or missing fields.",
                       details=[{"field": "season",
                                 "message": "Season must be one of: " + ", ".join(SEASONS) + "."}])
    return value


def validate_estimate_input(body: dict) -> dict:
    """Validate the body of POST /estimates: dataset features + optional season and current price."""
    errors = []

    def err(field, message):
        errors.append({"field": field, "message": message})

    for key in body:
        if key not in ESTIMATE_FIELDS:
            err(key, "Unknown field. Allowed fields: " + ", ".join(ESTIMATE_FIELDS) + ".")

    clean: dict = {}
    validate_features(body, err, clean)
    validate_nightly_price(body, err, clean)

    season = body.get("season")
    if season is not None and (not isinstance(season, str) or season not in SEASONS):
        err("season", "Season must be one of: " + ", ".join(SEASONS) + ".")
    clean["season"] = season if season in SEASONS else DEFAULT_SEASON

    if errors:
        raise ApiError("VALIDATION_ERROR", "The request contains invalid or missing fields.", details=errors)
    return clean


# -------------------------------------------------------------------- model --
def _plural(n, word):
    n = int(n) if float(n).is_integer() else n
    return f"{n} {word}" + ("" if n == 1 else "s")


def _feature_values(f: dict) -> list:
    """Additive model: one (feature, label, value) entry per contributing feature."""
    city = _canonical_city(f["city"])
    parts = [
        ("city", f"Location ({city or f['city']})", UNKNOWN_CITY_BASE),
        ("roomType", f"Room type ({f['roomType']})", ROOM_TYPE_ADJUSTMENT[f["roomType"]]),
        ("propertyType", f"Property type ({f['propertyType']})", PROPERTY_TYPE_ADJUSTMENT.get(f["propertyType"], 0.0)),
    ]
    if f["bedrooms"]:
        parts.append(("bedrooms", _plural(f["bedrooms"], "bedroom"), PER_BEDROOM * f["bedrooms"]))
    if f["bathrooms"] > 1:
        parts.append(("bathrooms", _plural(f["bathrooms"], "bathroom"),
                      PER_EXTRA_BATHROOM * (f["bathrooms"] - 1)))
    if f["accommodates"] > 2:
        parts.append(("accommodates", f"Accommodates {f['accommodates']} guests",
                      PER_EXTRA_GUEST * (f["accommodates"] - 2)))
    extra_beds = f["beds"] - max(f["bedrooms"], 1)
    if extra_beds > 0:
        parts.append(("beds", _plural(f["beds"], "bed"), PER_EXTRA_BED * extra_beds))
    for a in f.get("amenities", []):
        parts.append((f"amenity:{a}", a, AMENITY_PREMIUM.get(a, 0.0)))
    if f.get("hostIsSuperhost"):
        parts.append(("hostIsSuperhost", "Superhost", SUPERHOST_PREMIUM))
    rating = f.get("reviewScoresRating")
    if rating is not None and f.get("numberOfReviews", 0) > 0:
        parts.append(("reviewScoresRating", f"Guest rating {rating:g}/5",
                      RATING_PER_POINT * (rating - AVERAGE_RATING)))
    return parts


def _model_value(f: dict) -> float:
    return sum(v for _, _, v in _feature_values(f))


def _distance(f: dict, listing: dict) -> float:
    """Smaller is more similar. City and room type dominate."""
    a, b = set(f.get("amenities", [])), set(listing["amenities"])
    jaccard = len(a & b) / len(a | b) if a | b else 1.0
    return ((0.0 if f["city"].lower() == listing["city"].lower() else 3.0)
            + (0.0 if f["roomType"] == listing["roomType"] else 2.0)
            + (0.0 if f["propertyType"] == listing["propertyType"] else 0.8)
            + 0.3 * abs(f["accommodates"] - listing["accommodates"])
            + 0.8 * abs(f["bedrooms"] - listing["bedrooms"])
            + 0.2 * abs(f["beds"] - listing["beds"])
            + 0.5 * abs(f["bathrooms"] - listing["bathrooms"])
            + 1.0 * (1.0 - jaccard))


def _money(x: float) -> float:
    return float(round(x))


def estimate(features: dict) -> dict:
    """Estimate the nightly price for validated `features` (see validate_estimate_input)."""
    from .baku import is_baku, estimate_baku
    if is_baku(features["city"]):
        return estimate_baku(features)
    season = features.get("season") or DEFAULT_SEASON
    multiplier = SEASONS[season]
    model_value = _model_value(features)

    ranked = sorted(market_candidates(features["city"]), key=lambda l: (_distance(features, l), l["id"]))[:COMPARABLE_COUNT]
    weights, adjusted, comparables = [], [], []
    for listing in ranked:
        d = _distance(features, listing)
        weights.append(1.0 / (1.0 + d))
        adjusted.append(max(listing["nightlyPrice"] + model_value - _model_value(listing), 5.0))
        comparables.append({**listing, "amenities": list(listing["amenities"]),
                            "similarity": round(100.0 / (1.0 + d / 4.0))})

    # The historical comparables still determine market coverage and provide context.
    # Price and feature contributions now come from the trained model.
    from ml.predict import explain_price, metadata
    canonical = _canonical_city(features["city"])
    model_features = dict(features, city=canonical)
    kind = "extended" if features.get("hostIsSuperhost") or features.get("numberOfReviews", 0) else "core"
    owned = set(features.get("amenities", []))
    missing = [a for a in AMENITIES if a not in owned]
    raw, contributions, base, changes = explain_price(model_features, kind, missing)
    market_value = max(1.0, raw)
    price = market_value * multiplier
    # Retain the existing indicative comparable-spread range, not a statistical interval.
    total_w = sum(weights)
    comparable_mean = sum(w * p for w, p in zip(weights, adjusted)) / total_w
    variance = sum(w * (p - comparable_mean) ** 2 for w, p in zip(weights, adjusted)) / total_w
    half_width = min(max(0.10 * price, math.sqrt(variance) * multiplier), 0.35 * price)
    price_range = {"min": _money(price - half_width), "max": _money(price + half_width)}

    labels = {"city": "Location", "property_type": "Property type", "room_type": "Room type",
              "host_is_superhost": "Superhost", "number_of_reviews": "Review count",
              "review_scores_rating": "Review rating"}
    factors = [{"feature": "modelBase", "label": "Model baseline", "impact": round(base, 2)}]
    for key, value in contributions.items():
        if key == "city" or abs(value) >= 0.005:
            factors.append({"feature": key, "label": labels.get(key, key.removeprefix("amenity_").replace("_", " ").capitalize()),
                            "impact": round(value, 2)})
    if market_value != raw:
        factors.append({"feature": "floor", "label": "Minimum estimate adjustment", "impact": round(market_value - raw, 2)})
    if season != DEFAULT_SEASON:
        factors.append({"feature": "season", "label": f"{season.capitalize()} season",
                        "impact": round(price - market_value, 2)})
    suggestions = sorted(
        ({"amenity": a, "label": a, "estimatedIncrease": _money((max(1.0, raw + delta) - market_value) * multiplier)}
         for a, delta in changes.items() if _money((max(1.0, raw + delta) - market_value) * multiplier) > 0),
        key=lambda s: (-s["estimatedIncrease"], s["amenity"]))[:3]

    city_known = _canonical_city(features["city"]) is not None
    same_city = sum(1 for c in comparables if c["city"].lower() == features["city"].lower())
    if not city_known or comparables[0]["similarity"] < 50:
        confidence = "low"
    elif same_city >= 3 and comparables[0]["similarity"] >= 70:
        confidence = "high"
    else:
        confidence = "medium"

    current = features.get("nightlyPrice")
    return {
        "estimatedPrice": _money(price),
        "currency": CURRENCY,
        "priceRange": price_range,
        "season": season,
        "confidence": confidence,
        "factors": factors,
        "comparables": comparables,
        "suggestions": suggestions,
        "summary": _summary(features, price, factors, len(comparables), city_known),
        "model": {"name": metadata()["version"] + "-" + kind,
                  "note": "Trained LightGBM on historical Kaggle prices; currency unverified. "
                          "Factors are model contributions, not causal effects. Suggestions are model what-if estimates. "
                          "Season, range and confidence are heuristic; price comparison with USD is disabled."},
        "input": {k: features.get(k) for k in FEATURE_FIELDS},
        "modelInput": to_dataset_row(features),
        "currentPrice": current,
        "priceStatus": None,
    }


def _price_status(current: Optional[float], price_range: dict) -> Optional[str]:
    if current is None:
        return None
    if current < price_range["min"]:
        return "underpriced"
    if current > price_range["max"]:
        return "overpriced"
    return "fair"


def _summary(features: dict, price: float, factors: list, n_comps: int, city_known: bool) -> str:
    """Plain-language summary of model contributions (not an LLM response)."""
    drivers = sorted((f for f in factors if f["feature"] not in ("city", "market", "modelBase", "floor")),
                     key=lambda f: -abs(f["impact"]))
    up = [f["label"] for f in drivers if f["impact"] > 0][:2]
    down = [f["label"] for f in drivers if f["impact"] < 0][:1]
    text = (f"{features['propertyType']} ({features['roomType']}) in {features['city']} for "
            f"{_plural(features['accommodates'], 'guest')}: estimated at about {round(price)} dataset price units per night, "
            f"using a trained LightGBM model, with {n_comps} historical comparable listings for context.")
    if up:
        text += " The price is pushed up mostly by: " + ", ".join(up) + "."
    if down:
        text += " It is held back by: " + down[0] + "."
    if not city_known:
        text += (" We have no market data for this city yet, so the estimate relies on listings "
                 "from other cities and is less reliable.")
    return text


def form_options() -> dict:
    """Values the frontend needs to build the apartment / estimate forms (dataset values)."""
    return {
        "propertyTypes": list(PROPERTY_TYPES),
        "roomTypes": list(ROOM_TYPES),
        "amenities": [{"value": a, "label": a} for a in AMENITIES],
        "seasons": list(SEASONS),
        "cities": list(CITIES) + (["Baku"] if "Baku" not in CITIES else []),
        "datasetCities": list(CITIES),
        "propertyTypesByRoom": PROPERTY_TYPES_BY_ROOM,
        "currency": CURRENCY,
    }
