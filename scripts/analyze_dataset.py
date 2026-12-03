from pathlib import Path
from collections import Counter
import json
import pandas as pd

DATA_DIR = Path(__file__).resolve().parents[1] / "data" / "raw"

train = pd.read_csv(
    DATA_DIR / "airbnb_train.csv",
    low_memory=False
)

test = pd.read_csv(
    DATA_DIR / "airbnb_test.csv",
    low_memory=False
)

submission = pd.read_csv(
    DATA_DIR / "airbnb_sample_submission.csv"
)


print("\n=== DATASET DIMENSIONS ===")

print("Training:", train.shape)
print("Testing:", test.shape)
print("Submission:", submission.shape)


print("\n=== TRAINING COLUMNS ===")

print(train.columns.tolist())


print("\n=== TESTING COLUMNS ===")

print(test.columns.tolist())


print("\n=== COLUMN DIFFERENCES ===")

print(
    "Only in training:",
    sorted(set(train.columns) - set(test.columns))
)

print(
    "Only in testing:",
    sorted(set(test.columns) - set(train.columns))
)


print("\n=== DATA TYPES ===")

print(train.dtypes)


print("\n=== MISSING VALUES ===")

missing = pd.DataFrame({
    "missing_count": train.isna().sum(),
    "missing_percent": train.isna().mean() * 100
})

print(
    missing.sort_values(
        "missing_percent",
        ascending=False
    )
)


print("\n=== DUPLICATES ===")

print("Training duplicates:", train.duplicated().sum())
print("Testing duplicates:", test.duplicated().sum())


print("\n=== CATEGORICAL FEATURES ===")

categorical_features = [
    "city",
    "property_type",
    "room_type",
    "host_is_superhost"
]

for column in categorical_features:
    if column in train.columns:
        print(f"\n{column}:")
        print(train[column].value_counts(dropna=False))


print("\n=== PRICE INFORMATION ===")

if "price" in train.columns:
    print(train["price"].head(10))
    print(train["price"].describe())
    print("Price data type:", train["price"].dtype)


print("\n=== AMENITIES EXAMPLES ===")

if "amenities" in train.columns:
    print(train["amenities"].head(5).tolist())


print("\n=== SAMPLE TRAINING RECORDS ===")

print(train.head(3).T)
print("\n=== ALL AVAILABLE LOCATIONS ===")

print(
    train["city"]
    .value_counts()
    .to_string()
)


print("\n=== ALL PROPERTY TYPES ===")

print(
    train["property_type"]
    .value_counts()
    .to_string()
)
print("\n=== MOST COMMON AMENITIES ===")

amenity_counts = Counter()

for value in train["amenities"]:
    amenities = json.loads(value)
    amenity_counts.update(amenities)

print("Unique amenities:", len(amenity_counts))

for amenity, count in amenity_counts.most_common(40):
    percentage = count / len(train) * 100

    print(
        f"{amenity}: {count} ({percentage:.2f}%)"
    )

print("\n=== LISTING ID CHECK ===")

print(
    "Duplicate training IDs:",
    train["id"].duplicated().sum()
)

print(
    "Duplicate testing IDs:",
    test["id"].duplicated().sum()
)

common_ids = set(train["id"]) & set(test["id"])

print(
    "Overlapping train and test IDs:",
    len(common_ids)
)

print("\n=== PROPERTY FEATURE STATISTICS ===")

features = [
    "accommodates",
    "bedrooms",
    "bathrooms",
    "beds",
    "number_of_reviews",
    "review_scores_rating"
]

print(train[features].describe().T)
