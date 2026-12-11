"""Load the built-in market sample so "Similar listings" works right after cloning.

data/sample/market_sample.csv.gz holds a small sample of real Kaggle TRAINING listings (built by
scripts/build_market_sample.py). On startup, if the market_listings table is empty, the backend loads it,
so nobody has to download the full Kaggle CSV or run an import. A full import
(python -m scripts.import_listings) replaces the sample with all training listings; after that the table
is no longer empty and the sample is never loaded again.

SMARTHOST_MARKET_SAMPLE can point to another sample file, or be "off" to start with an empty market table
(the tests do this).
"""
import csv
import gzip
import logging
import os
from pathlib import Path

logger = logging.getLogger("smarthost")

DEFAULT_SAMPLE = Path(__file__).resolve().parents[1] / "data" / "sample" / "market_sample.csv.gz"
COLUMNS = ("id", "name", "city", "property_type", "room_type", "accommodates", "bedrooms", "beds",
           "bathrooms", "amenities", "host_is_superhost", "number_of_reviews", "review_scores_rating",
           "latitude", "longitude", "price")
_INSERT = f"INSERT INTO market_listings ({', '.join(COLUMNS)}) VALUES ({', '.join('?' for _ in COLUMNS)})"


def sample_path():
    """The sample file to load, or None when loading is switched off."""
    setting = os.environ.get("SMARTHOST_MARKET_SAMPLE", "").strip()
    if setting.lower() in ("off", "0", "false", "none"):
        return None
    return Path(setting) if setting else DEFAULT_SAMPLE


def _row(record):
    def optional(value, cast):
        return None if value == "" else cast(value)
    return (int(record["id"]), record["name"], record["city"], record["property_type"], record["room_type"],
            int(record["accommodates"]), int(record["bedrooms"]), int(record["beds"]), float(record["bathrooms"]),
            record["amenities"], optional(record["host_is_superhost"], int), int(record["number_of_reviews"]),
            optional(record["review_scores_rating"], float), float(record["latitude"]),
            float(record["longitude"]), float(record["price"]))


def load_sample_if_empty(conn) -> int:
    """Insert the sample into an empty market table inside `conn`'s transaction. Returns rows loaded."""
    path = sample_path()
    if path is None or not path.is_file():
        return 0
    if conn.execute("SELECT 1 FROM market_listings LIMIT 1").fetchone():
        return 0   # full import or sample already present: never overwrite real data
    with gzip.open(path, "rt", encoding="utf-8", newline="") as source:
        rows = [_row(record) for record in csv.DictReader(source)]
    conn.executemany(_INSERT, rows)
    conn.execute("INSERT OR REPLACE INTO app_metadata VALUES ('market_source', 'sample')")
    logger.info("Loaded %d sample market listings from %s", len(rows), path.name)
    return len(rows)
