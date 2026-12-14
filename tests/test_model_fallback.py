"""Estimates without imported market data, demo apartments in dataset cities, and FR-07 suggestions."""
import pytest
from fastapi.testclient import TestClient

from app.database import connect_db, initialize_application
from app.dataset_schema import CITIES
from app.errors import ApiError
from app.main import app
from app.market_data import MarketDataUnavailable, market_candidates
from app.store import _LEGACY_DEMO, _seed

HOST_A = {"Authorization": "Bearer user-a-token"}
GUEST = {"Authorization": "Bearer guest-token"}
LONDON = {"city": "London", "propertyType": "Entire rental unit", "roomType": "Entire home/apt",
          "accommodates": 4, "bedrooms": 2, "beds": 2, "bathrooms": 1, "amenities": ["Wifi", "Kitchen"]}


@pytest.fixture
def client():
    with TestClient(app) as c:   # app startup initializes the (empty-market) test database
        yield c


# ------------------------------------------------- no market data imported ----
def test_missing_market_data_is_503_not_500(demo_db):
    with pytest.raises(MarketDataUnavailable) as caught:
        market_candidates("London")
    assert isinstance(caught.value, ApiError)
    assert caught.value.status == 503 and "empty" in caught.value.message


def test_estimate_uses_model_alone_without_market_data(client):
    r = client.post("/api/v1/estimates", json=LONDON, headers=HOST_A)
    assert r.status_code == 200
    d = r.json()["data"]
    assert d["estimatedPrice"] > 0
    assert d["comparables"] == []
    assert d["marketDataAvailable"] is False and "import" in d["marketDataNote"]
    assert d["priceRange"]["min"] < d["estimatedPrice"] < d["priceRange"]["max"]
    assert d["priceRange"]["max"] - d["priceRange"]["min"] == pytest.approx(0.4 * d["estimatedPrice"], abs=2)
    assert d["confidence"] == "medium"
    assert any(f["feature"] == "modelBase" for f in d["factors"])   # factors still come from the model


def test_unknown_city_is_still_a_validation_error(client):
    r = client.post("/api/v1/estimates", json={**LONDON, "city": "Gabala"}, headers=HOST_A)
    assert r.status_code == 400


# ------------------------------------------------------- demo apartments ----
def test_demo_apartments_are_in_dataset_cities():
    assert all(item["city"] in CITIES for item in _seed())


def test_every_demo_apartment_gets_an_estimate(client):
    for item in _seed():
        r = client.get(f"/api/v1/apartments/{item['id']}/estimate", headers={"Authorization": "Bearer admin-token"})
        assert r.status_code == 200, (item["id"], r.json())


def test_guest_can_view_estimates_of_demo_apartments(client):
    r = client.get("/api/v1/apartments/apt_201/estimate", headers=GUEST)
    assert r.status_code == 200 and r.json()["data"]["estimatedPrice"] > 0


def test_old_databases_get_their_demo_apartments_moved(demo_db):
    old_title, old_city, old_desc = _LEGACY_DEMO["apt_101"]
    with connect_db() as conn:
        # apt_101 looks exactly like the original Baku seed; apt_102 was edited by its owner.
        conn.execute("UPDATE apartments SET title = ?, city = ?, description = ? WHERE id = 'apt_101'",
                     (old_title, old_city, old_desc))
        conn.execute("UPDATE apartments SET title = 'My own studio', city = 'Baku' WHERE id = 'apt_102'")
    initialize_application()   # runs on every backend start
    with connect_db() as conn:
        rows = {r["id"]: (r["title"], r["city"]) for r in conn.execute("SELECT id, title, city FROM apartments")}
    assert rows["apt_101"] == ("Sunny flat near Vondelpark", "Amsterdam")
    assert rows["apt_102"] == ("My own studio", "Baku")   # user changes are never overwritten


# ------------------------------------------------------ FR-07 suggestions ----
def test_suggestions_are_positive_and_never_location_bound(client):
    d = client.post("/api/v1/estimates", json=LONDON, headers=HOST_A).json()["data"]
    names = [s["amenity"] for s in d["suggestions"]]
    assert 0 < len(names) <= 3
    assert "Waterfront" not in names and "Elevator" not in names
    assert not set(names) & set(LONDON["amenities"])
    increases = [s["estimatedIncrease"] for s in d["suggestions"]]
    assert all(i > 0 for i in increases) and increases == sorted(increases, reverse=True)
