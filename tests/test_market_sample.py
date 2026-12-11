"""The built-in market sample: similar listings work on a fresh clone without any import."""
import csv
import gzip
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.database import connect_db, initialize_application
from app.dataset_schema import AMENITIES, CITIES
from app.main import app
from app.market_sample import DEFAULT_SAMPLE

HOST_A = {"Authorization": "Bearer user-a-token"}
LONDON = {"city": "London", "propertyType": "Entire rental unit", "roomType": "Entire home/apt",
          "accommodates": 4, "bedrooms": 2, "beds": 2, "bathrooms": 1, "amenities": ["Wifi", "Kitchen"]}
MANIFEST = Path(__file__).resolve().parents[1] / "data" / "raw" / "split_ids.json"


def sample_rows():
    with gzip.open(DEFAULT_SAMPLE, "rt", encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))


@pytest.fixture
def with_sample(monkeypatch):
    monkeypatch.setenv("SMARTHOST_MARKET_SAMPLE", str(DEFAULT_SAMPLE))


def market_count():
    with connect_db() as conn:
        return conn.execute("SELECT COUNT(*) FROM market_listings").fetchone()[0]


# ------------------------------------------------------------- sample file ----
def test_sample_file_is_committed_and_small():
    assert DEFAULT_SAMPLE.is_file()
    assert DEFAULT_SAMPLE.stat().st_size < 2_000_000      # keeps the repo light


def test_sample_covers_every_dataset_city_with_valid_rows():
    rows = sample_rows()
    assert {r["city"] for r in rows} == set(CITIES)
    assert len({r["id"] for r in rows}) == len(rows)       # unique listings
    for r in rows:
        assert float(r["price"]) > 0 and int(r["accommodates"]) >= 1
        assert r["bedrooms"] != "" and r["beds"] != "" and r["bathrooms"] != ""
        assert set(json.loads(r["amenities"])) <= set(AMENITIES)


@pytest.mark.skipif(not MANIFEST.is_file(), reason="needs the local Kaggle split (data/raw/split_ids.json)")
def test_sample_contains_training_listings_only():
    splits = json.loads(MANIFEST.read_text(encoding="utf-8"))["splits"]
    ids = {int(r["id"]) for r in sample_rows()}
    assert ids <= set(splits["train"])
    assert not ids & (set(splits["validation"]) | set(splits["test"]))


# ------------------------------------------------------------ auto-loading ----
def test_fresh_start_loads_the_sample_once(with_sample):
    initialize_application()
    loaded = market_count()
    assert loaded == len(sample_rows())
    initialize_application()                               # a restart must not load it again
    assert market_count() == loaded
    with connect_db() as conn:
        assert conn.execute("SELECT value FROM app_metadata WHERE key='market_source'").fetchone()[0] == "sample"


def test_sample_never_overwrites_imported_listings(market_db, with_sample):
    # market_db (set up first, sample off) holds imported listings; turning the sample on later
    # must not add it on top of them.
    before = market_count()
    initialize_application()
    assert market_count() == before


def test_sample_can_be_switched_off():
    initialize_application()                               # conftest sets SMARTHOST_MARKET_SAMPLE=off
    assert market_count() == 0


def test_similar_listings_work_right_after_cloning(with_sample):
    with TestClient(app) as client:
        d = client.post("/api/v1/estimates", json=LONDON, headers=HOST_A).json()["data"]
    assert d["marketDataAvailable"] is True
    assert len(d["comparables"]) == 5
    assert all(c["city"] == "London" for c in d["comparables"])
