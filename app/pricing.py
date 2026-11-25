"""Baseline nightly-price estimator (FR-03, FR-04, FR-06, FR-07).

Until the scikit-learn / XGBoost model trained on the Kaggle dataset is ready,
SmartHost estimates prices with a transparent "comparables" approach that
property appraisers also use:

1. A simple additive model assigns a value to every feature (location, type,
   rooms, capacity, amenities). These values are also the per-feature
   explanation returned to the client ("factors").
2. The K most similar market listings are selected (comparable listings).
3. Each comparable's real price is adjusted for the feature differences between
   it and the requested apartment, and the adjusted prices are averaged,
   weighted by similarity.
4. A season multiplier is applied and a price range is derived from how much
   the adjusted comparables disagree with each other.

Everything here is framework independent. `estimate()` takes a validated
feature dict and returns a plain dict, so it can later be replaced by a call
to the trained ML model without touching the API layer.
"""
import math
from typing import Optional

from .errors import ApiError
from .market_data import MARKET_LISTINGS
from .validation import AMENITIES, PROPERTY_TYPES

MODEL_NAME = "baseline-comparables-v1"
CURRENCY = "USD"
COMPARABLE_COUNT = 5

# ------------------------------------------------------- model coefficients --
CITY_BASE = {"Baku": 40.0, "Gabala": 34.0, "Quba": 30.0, "Shamakhi": 30.0,
             "Sheki": 28.0, "Ganja": 26.0, "Lankaran": 25.0}
UNKNOWN_CITY_BASE = 30.0
TYPE_ADJUSTMENT = {"apartment": 0.0, "studio": -6.0, "house": 12.0, "loft": 8.0}
PER_BEDROOM = 12.0
PER_EXTRA_BATHROOM = 7.0         # every bathroom after the first
PER_EXTRA_GUEST = 3.0            # every guest after the second
AMENITY_PREMIUM = {"wifi": 2.0, "kitchen": 4.0, "parking": 4.0, "air_conditioning": 5.0,
                   "balcony": 3.0, "washer": 3.0, "tv": 2.0, "pool": 22.0,
                   "elevator": 2.0, "sea_view": 15.0}
AMENITY_LABELS = {"wifi": "Wi-Fi", "kitchen": "Kitchen", "parking": "Parking",
                  "air_conditioning": "Air conditioning", "balcony": "Balcony",
                  "washer": "Washer", "tv": "TV", "pool": "Pool",
                  "elevator": "Elevator", "sea_view": "Sea view"}
SEASONS = {"low": 0.85, "mid": 1.0, "high": 1.2}
DEFAULT_SEASON = "mid"

FEATURE_FIELDS = ("city", "propertyType", "guests", "bedrooms", "bathrooms", "amenities")
ESTIMATE_FIELDS = FEATURE_FIELDS + ("season", "nightlyPrice")
REQUIRED_ESTIMATE_FIELDS = ("city", "propertyType", "guests", "bedrooms", "bathrooms")


# --------------------------------------------------------------- validation --
def _is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _canonical_city(city: str) -> Optional[str]:
    for known in CITY_BASE:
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
    """Validate the body of POST /estimates; same rules as the apartment fields."""
    errors = []

    def err(field, message):
        errors.append({"field": field, "message": message})

    for key in body:
        if key not in ESTIMATE_FIELDS:
            err(key, "Unknown field. Allowed fields: " + ", ".join(ESTIMATE_FIELDS) + ".")
    for key in REQUIRED_ESTIMATE_FIELDS:
        if body.get(key) is None:
            err(key, "This field is required.")

    clean: dict = {}
    city = body.get("city")
    if city is not None:
        if not isinstance(city, str) or not 2 <= len(city.strip()) <= 60:
            err("city", "City must be a string of 2 to 60 characters.")
        else:
            clean["city"] = city.strip()

    ptype = body.get("propertyType")
    if ptype is not None:
        if ptype not in PROPERTY_TYPES:
            err("propertyType", "Property type must be one of: " + ", ".join(PROPERTY_TYPES) + ".")
        else:
            clean["propertyType"] = ptype

    for name, label, lo, hi in (("guests", "Guests", 1, 16), ("bedrooms", "Bedrooms", 0, 10),
                                ("bathrooms", "Bathrooms", 1, 10)):
        v = body.get(name)
        if v is None:
            continue
        if not _is_int(v):
            err(name, f"{label} must be an integer.")
        elif not lo <= v <= hi:
            err(name, f"{label} must be between {lo} and {hi}.")
        else:
            clean[name] = v

    amenities = body.get("amenities") or []
    if not isinstance(amenities, list):
        err("amenities", "Amenities must be an array of strings.")
    else:
        bad = [a for a in amenities if not isinstance(a, str) or a not in AMENITIES]
        if bad:
            err("amenities", "Unsupported amenities: " + ", ".join(map(str, bad))
                + ". Allowed: " + ", ".join(AMENITIES) + ".")
        else:
            clean["amenities"] = list(dict.fromkeys(amenities))

    season = body.get("season")
    if season is not None and (not isinstance(season, str) or season not in SEASONS):
        err("season", "Season must be one of: " + ", ".join(SEASONS) + ".")
    clean["season"] = season if season in SEASONS else DEFAULT_SEASON

    price = body.get("nightlyPrice")
    if price is None:
        clean["nightlyPrice"] = None
    elif isinstance(price, bool) or not isinstance(price, (int, float)):
        err("nightlyPrice", "Nightly price must be a number.")
    elif not 1 <= price <= 10000:
        err("nightlyPrice", "Nightly price must be between 1 and 10000.")
    else:
        clean["nightlyPrice"] = round(float(price), 2)

    if errors:
        raise ApiError("VALIDATION_ERROR", "The request contains invalid or missing fields.", details=errors)
    return clean


# -------------------------------------------------------------------- model --
def _feature_values(f: dict) -> list:
    """Additive model: one (feature, label, value) entry per contributing feature."""
    city = _canonical_city(f["city"])
    parts = [("city", f"Location ({city or f['city']})",
              CITY_BASE[city] if city else UNKNOWN_CITY_BASE),
             ("propertyType", f"Property type ({f['propertyType']})", TYPE_ADJUSTMENT[f["propertyType"]])]
    if f["bedrooms"]:
        parts.append(("bedrooms", f"{f['bedrooms']} bedroom(s)", PER_BEDROOM * f["bedrooms"]))
    if f["bathrooms"] > 1:
        parts.append(("bathrooms", f"{f['bathrooms']} bathrooms",
                      PER_EXTRA_BATHROOM * (f["bathrooms"] - 1)))
    if f["guests"] > 2:
        parts.append(("guests", f"Room for {f['guests']} guests", PER_EXTRA_GUEST * (f["guests"] - 2)))
    for a in f.get("amenities", []):
        parts.append((f"amenity:{a}", AMENITY_LABELS[a], AMENITY_PREMIUM[a]))
    return parts


def _model_value(f: dict) -> float:
    return sum(v for _, _, v in _feature_values(f))


def _distance(f: dict, listing: dict) -> float:
    """Smaller is more similar. City and property type dominate."""
    a, b = set(f.get("amenities", [])), set(listing["amenities"])
    jaccard = len(a & b) / len(a | b) if a | b else 1.0
    return ((0.0 if f["city"].lower() == listing["city"].lower() else 3.0)
            + (0.0 if f["propertyType"] == listing["propertyType"] else 1.5)
            + 0.3 * abs(f["guests"] - listing["guests"])
            + 0.8 * abs(f["bedrooms"] - listing["bedrooms"])
            + 0.5 * abs(f["bathrooms"] - listing["bathrooms"])
            + 1.0 * (1.0 - jaccard))


def _money(x: float) -> float:
    return float(round(x))


def estimate(features: dict) -> dict:
    """Estimate the nightly price for validated `features` (see validate_estimate_input)."""
    season = features.get("season") or DEFAULT_SEASON
    multiplier = SEASONS[season]
    model_value = _model_value(features)

    ranked = sorted(MARKET_LISTINGS, key=lambda l: (_distance(features, l), l["id"]))[:COMPARABLE_COUNT]
    weights, adjusted = [], []
    comparables = []
    for listing in ranked:
        d = _distance(features, listing)
        w = 1.0 / (1.0 + d)
        adj = listing["nightlyPrice"] + model_value - _model_value(listing)
        weights.append(w)
        adjusted.append(max(adj, 5.0))
        comparables.append({**listing, "amenities": list(listing["amenities"]),
                            "similarity": round(100.0 / (1.0 + d / 4.0))})

    total_w = sum(weights)
    market_value = sum(w * p for w, p in zip(weights, adjusted)) / total_w
    variance = sum(w * (p - market_value) ** 2 for w, p in zip(weights, adjusted)) / total_w
    price = market_value * multiplier

    half_width = min(max(0.10 * price, math.sqrt(variance) * multiplier), 0.35 * price)
    price_range = {"min": _money(price - half_width), "max": _money(price + half_width)}

    factors = [{"feature": key, "label": label, "impact": round(value, 2)}
               for key, label, value in _feature_values(features)
               if key == "city" or value != 0]
    market_adj = market_value - model_value
    if abs(market_adj) >= 0.5:
        factors.append({"feature": "market", "label": "Comparable listings adjustment",
                        "impact": round(market_adj, 2)})
    if season != DEFAULT_SEASON:
        factors.append({"feature": "season", "label": f"{season.capitalize()} season",
                        "impact": round(price - market_value, 2)})

    owned = set(features.get("amenities", []))
    suggestions = sorted(
        ({"amenity": a, "label": AMENITY_LABELS[a],
          "estimatedIncrease": _money(AMENITY_PREMIUM[a] * multiplier)}
         for a in AMENITIES if a not in owned),
        key=lambda s: (-s["estimatedIncrease"], s["amenity"]))[:3]

    city_known = _canonical_city(features["city"]) is not None
    same_city = sum(1 for c in comparables if c["city"].lower() == features["city"].lower())
    if not city_known:
        confidence = "low"
    elif same_city >= 3 and comparables[0]["similarity"] >= 70:
        confidence = "high"
    else:
        confidence = "medium"

    result = {
        "estimatedPrice": _money(price),
        "currency": CURRENCY,
        "priceRange": price_range,
        "season": season,
        "confidence": confidence,
        "factors": factors,
        "comparables": comparables,
        "suggestions": suggestions,
        "summary": _summary(features, price, factors, len(comparables), city_known),
        "model": {"name": MODEL_NAME,
                  "note": "Baseline estimator based on comparable listings; will be replaced by "
                          "the ML model trained on the Kaggle dataset."},
        "input": {k: features[k] for k in FEATURE_FIELDS},
    }

    current = features.get("nightlyPrice")
    result["currentPrice"] = current
    result["priceStatus"] = _price_status(current, price_range)
    return result


def _price_status(current: Optional[float], price_range: dict) -> Optional[str]:
    if current is None:
        return None
    if current < price_range["min"]:
        return "underpriced"
    if current > price_range["max"]:
        return "overpriced"
    return "fair"


def _summary(features: dict, price: float, factors: list, n_comps: int, city_known: bool) -> str:
    """Plain-language explanation (placeholder for the LLM explanation, FR-05)."""
    drivers = sorted((f for f in factors if f["feature"] not in ("city", "market")),
                     key=lambda f: -abs(f["impact"]))
    up = [f["label"].lower() for f in drivers if f["impact"] > 0][:2]
    down = [f["label"].lower() for f in drivers if f["impact"] < 0][:1]
    article = "An" if features["propertyType"][0] in "aeiou" else "A"
    text = (f"{article} {features['propertyType']} in {features['city']} for {features['guests']} guest(s) "
            f"is estimated at about ${round(price)} per night, based on {n_comps} comparable listings.")
    if up:
        text += " The price is pushed up mostly by " + " and ".join(up) + "."
    if down:
        text += " It is held back by " + down[0] + "."
    if not city_known:
        text += (" We have no market data for this city yet, so the estimate relies on listings "
                 "from other cities and is less reliable.")
    return text


def form_options() -> dict:
    """Values the frontend needs to build the apartment / estimate forms."""
    return {
        "propertyTypes": list(PROPERTY_TYPES),
        "amenities": [{"value": a, "label": AMENITY_LABELS[a]} for a in AMENITIES],
        "seasons": list(SEASONS),
        "cities": sorted(CITY_BASE),
        "currency": CURRENCY,
    }
