"""Listing features shared with the Kaggle "Airbnb Rental Price Prediction" dataset.

Dataset: https://www.kaggle.com/competitions/rental-price-predict/data
(airbnb_train.csv, Inside Airbnb style columns, ~200k listings, 52 features).

The price model will be trained on that dataset, so the details a host enters
must be the same features, with the same allowed values, as the dataset columns.
This module is the single place that defines them:

* the allowed values for categorical columns (room_type, property_type, amenities);
* FEATURE_COLUMNS: API field name (camelCase, like the rest of our API) ->
  dataset column name (snake_case, exactly as in the CSV);
* to_dataset_row(): converts validated API data into one dataset-shaped row,
  ready to be passed to the trained model's preprocessing pipeline.

Columns that a host cannot know for a new listing (host_id, availability_*,
estimated_revenue_l365d, review dates, ...) are intentionally not collected.

The category catalogue is generated from the actual training CSV.
"""
import json
from pathlib import Path

_CATALOGUE = json.loads(Path(__file__).with_name("dataset_categories.json").read_text(encoding="utf-8"))
CITIES = tuple(_CATALOGUE["cities"])
ROOM_TYPES = ("Entire home/apt", "Private room", "Shared room", "Hotel room")
PROPERTY_TYPES = tuple(_CATALOGUE["propertyTypes"])
PROPERTY_TYPES_BY_ROOM = _CATALOGUE["propertyTypesByRoom"]

# Stable application categories, including existing API values for compatibility.
AMENITIES = (
    "Wifi", "Kitchen", "Air conditioning", "Heating", "Washer", "Dryer", "TV",
    "Free parking on premises", "Pool", "Hot tub", "Elevator", "Gym",
    "Dedicated workspace", "Self check-in", "Patio or balcony", "Waterfront",
    "Hot water", "Dishwasher", "Microwave", "Refrigerator", "Pets allowed",
)

# Explicit aliases, not substring matching (e.g. Pool view is not a pool).
AMENITY_ALIASES = {
    "private pool": "Pool", "shared pool": "Pool",
    "private hot tub": "Hot tub", "shared hot tub": "Hot tub",
    "central heating": "Heating",
    "wi-fi": "Wifi",
}
_CANONICAL_AMENITIES = {value.casefold(): value for value in AMENITIES}


def normalize_amenities(value):
    """Convert raw CSV JSON or API lists into supported amenity categories."""
    if isinstance(value, str):
        value = json.loads(value)
    if value is None:
        return []
    if not isinstance(value, list) or any(not isinstance(a, str) for a in value):
        raise ValueError("Amenities must be a list of strings")
    normalized = set()
    for item in value:
        key = item.strip().casefold()
        canonical = AMENITY_ALIASES.get(key, _CANONICAL_AMENITIES.get(key))
        if canonical is not None:
            normalized.add(canonical)
    return [a for a in AMENITIES if a in normalized]


# API field -> dataset column. Only these features are sent to the model.
FEATURE_COLUMNS = {
    "city": "city",
    "propertyType": "property_type",
    "roomType": "room_type",
    "accommodates": "accommodates",
    "bedrooms": "bedrooms",
    "beds": "beds",
    "bathrooms": "bathrooms",
    "amenities": "amenities",
    "hostIsSuperhost": "host_is_superhost",
    "numberOfReviews": "number_of_reviews",
    "reviewScoresRating": "review_scores_rating",
    "latitude": "latitude",
    "longitude": "longitude",
}

# Apartment fields that also exist in the dataset but are not model features.
TEXT_COLUMNS = {"title": "name", "description": "description"}
TARGET_COLUMN = ("nightlyPrice", "price")

# Features a host must always provide; the rest are optional.
REQUIRED_FEATURES = ("city", "propertyType", "roomType", "accommodates",
                     "bedrooms", "beds", "bathrooms")
FEATURE_DEFAULTS = {"amenities": [], "hostIsSuperhost": False, "numberOfReviews": 0,
                    "reviewScoresRating": None, "latitude": None, "longitude": None}


def to_dataset_row(features: dict) -> dict:
    """Return the features keyed by dataset column name (input format for the ML model)."""
    row = {}
    for field, column in FEATURE_COLUMNS.items():
        value = features.get(field, FEATURE_DEFAULTS.get(field))
        if field == "amenities":
            value = normalize_amenities(value)
        elif field == "hostIsSuperhost":
            value = None if value is None else ("t" if value else "f")
        row[column] = value
    return row
