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

NOTE: the value lists below are the standard Inside Airbnb values. When
airbnb_train.csv is available, check them against the real data (for example
`df["property_type"].value_counts()`) and extend them if needed.
"""

# room_type: the four values used by Airbnb / Inside Airbnb.
ROOM_TYPES = ("Entire home/apt", "Private room", "Shared room", "Hotel room")

# property_type: the most common values in Inside Airbnb data.
PROPERTY_TYPES = (
    "Entire rental unit", "Entire home", "Entire condo", "Entire serviced apartment",
    "Entire loft", "Entire townhouse", "Entire guest suite", "Entire guesthouse",
    "Entire villa", "Entire cottage",
    "Private room in rental unit", "Private room in home", "Private room in condo",
    "Private room in bed and breakfast",
    "Shared room in rental unit", "Shared room in hostel",
    "Room in hotel", "Room in boutique hotel", "Room in aparthotel",
)

# amenities: strings exactly as they appear in the dataset's `amenities` list.
AMENITIES = (
    "Wifi", "Kitchen", "Air conditioning", "Heating", "Washer", "Dryer", "TV",
    "Free parking on premises", "Pool", "Hot tub", "Elevator", "Gym",
    "Dedicated workspace", "Self check-in", "Patio or balcony", "Waterfront",
)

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
            value = list(value or [])
        elif field == "hostIsSuperhost":
            value = "t" if value else "f"  # the dataset stores booleans as "t"/"f"
        row[column] = value
    return row
