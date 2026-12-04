"""Tests for the price estimate endpoints (POST /estimates, GET /apartments/{id}/estimate, GET /options)."""
import pytest
from fastapi.testclient import TestClient

from app.dataset_schema import FEATURE_COLUMNS
from app.main import app
from app.service import store

client = TestClient(app)
A = {"Authorization": "Bearer user-a-token"}
ADMIN = {"Authorization": "Bearer admin-token"}

BASE = {"city": "London", "propertyType": "Entire rental unit", "roomType": "Entire home/apt",
        "accommodates": 4, "bedrooms": 2, "beds": 2, "bathrooms": 1, "amenities": ["Wifi", "Kitchen"]}


@pytest.fixture(autouse=True)
def fresh_store(market_db):
    from app.database import connect_db
    with connect_db() as conn:
        conn.execute("UPDATE apartments SET city = 'London'")
    yield


def estimate(body, headers=A):
    return client.post("/api/v1/estimates", json=body, headers=headers)


def price(body):
    return estimate(body).json()["data"]["estimatedPrice"]


# ------------------------------------------------------------- options ----
def test_options_is_public_and_lists_dataset_values():
    r = client.get("/api/v1/options")
    assert r.status_code == 200
    data = r.json()["data"]
    assert "Entire rental unit" in data["propertyTypes"]
    assert data["roomTypes"] == ["Entire home/apt", "Private room", "Shared room", "Hotel room"]
    assert {"value": "Pool", "label": "Pool"} in data["amenities"]
    assert data["seasons"] == ["low", "mid", "high"]
    assert "London" in data["cities"]


# ------------------------------------------------------ POST /estimates ----
def test_estimate_requires_token():
    r = client.post("/api/v1/estimates", json=BASE)
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "UNAUTHORIZED"


def test_estimate_returns_price_range_comparables_and_factors():
    r = estimate(BASE)
    assert r.status_code == 200
    d = r.json()["data"]
    assert d["currency"] == "UNVERIFIED"
    assert d["priceRange"]["min"] <= d["estimatedPrice"] <= d["priceRange"]["max"]
    assert len(d["comparables"]) == 5
    assert all(0 < c["similarity"] <= 100 for c in d["comparables"])
    assert d["comparables"][0]["city"] == "London"
    assert any(f["feature"] == "city" for f in d["factors"])
    assert d["season"] == "mid"
    assert d["priceStatus"] is None
    assert d["summary"]


def test_model_input_uses_dataset_column_names():
    d = estimate({**BASE, "hostIsSuperhost": True}).json()["data"]
    row = d["modelInput"]
    assert set(row) == set(FEATURE_COLUMNS.values())
    assert row["property_type"] == "Entire rental unit"
    assert row["room_type"] == "Entire home/apt"
    assert row["host_is_superhost"] == "t"
    assert row["number_of_reviews"] == 0 and row["review_scores_rating"] is None


def test_estimate_is_deterministic():
    assert estimate(BASE).json()["data"] == estimate(BASE).json()["data"]


def test_what_if_changes_move_the_price_in_the_right_direction():
    base = price(BASE)
    assert price({**BASE, "bedrooms": 3}) > base
    assert price({**BASE, "amenities": BASE["amenities"] + ["Pool"]}) > base
    assert price({**BASE, "hostIsSuperhost": True}) > base
    assert price({**BASE, "roomType": "Private room", "propertyType": "Private room in rental unit"}) < base
    assert price({**BASE, "numberOfReviews": 50, "reviewScoresRating": 4.95}) > \
        price({**BASE, "numberOfReviews": 50, "reviewScoresRating": 4.0})


def test_season_changes_price():
    assert price({**BASE, "season": "low"}) < price(BASE) < price({**BASE, "season": "high"})


def test_suggestions_exclude_owned_amenities_and_are_sorted():
    d = estimate({**BASE, "amenities": ["Pool"]}).json()["data"]
    names = [s["amenity"] for s in d["suggestions"]]
    assert "Pool" not in names
    increases = [s["estimatedIncrease"] for s in d["suggestions"]]
    assert increases == sorted(increases, reverse=True)


def test_price_status_disabled_for_unverified_currency():
    for value in (5, 9000):
        data = estimate({**BASE, "nightlyPrice": value}).json()["data"]
        assert data["currentPrice"] == value
        assert data["priceStatus"] is None


def test_half_bathrooms_are_accepted():
    assert estimate({**BASE, "bathrooms": 1.5}).status_code == 200
    r = estimate({**BASE, "bathrooms": 1.3})
    assert r.status_code == 400
    assert r.json()["error"]["details"][0]["field"] == "bathrooms"


def test_unknown_city_is_rejected():
    response = estimate({**BASE, "city": "Atlantis"})
    assert response.status_code == 400
    assert response.json()["error"]["details"][0]["field"] == "city"


def test_estimate_validation_errors_list_every_field():
    r = estimate({"city": "B", "propertyType": "apartment", "roomType": "Entire home", "accommodates": 0,
                  "bathrooms": True, "amenities": ["wifi"], "hostIsSuperhost": "yes",
                  "reviewScoresRating": 7, "season": "winter", "foo": 1})
    assert r.status_code == 400
    err = r.json()["error"]
    assert err["code"] == "VALIDATION_ERROR"
    fields = {d["field"] for d in err["details"]}
    assert {"city", "propertyType", "roomType", "accommodates", "bedrooms", "beds", "bathrooms",
            "amenities", "hostIsSuperhost", "reviewScoresRating", "season", "foo"} <= fields


def test_latitude_and_longitude_must_be_sent_together():
    assert estimate({**BASE, "latitude": 40.4, "longitude": 49.87}).status_code == 200
    r = estimate({**BASE, "latitude": 40.4})
    assert r.status_code == 400
    assert r.json()["error"]["details"][0]["field"] == "longitude"


def test_estimate_invalid_json():
    r = client.post("/api/v1/estimates", content=b"{not json", headers={**A, "Content-Type": "application/json"})
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "INVALID_JSON"


# ----------------------------------------- GET /apartments/{id}/estimate ----
def test_apartment_estimate_for_own_apartment():
    r = client.get("/api/v1/apartments/apt_101/estimate", headers=A)
    assert r.status_code == 200
    d = r.json()["data"]
    assert d["apartmentId"] == "apt_101"
    assert d["currentPrice"] == 65.0
    assert d["priceStatus"] is None
    assert d["modelInput"]["room_type"] == "Entire home/apt"


def test_apartment_estimate_without_price_has_no_status():
    d = client.get("/api/v1/apartments/apt_301/estimate", headers=ADMIN).json()["data"]
    assert d["currentPrice"] is None and d["priceStatus"] is None


def test_apartment_estimate_hides_other_users_apartments():
    r = client.get("/api/v1/apartments/apt_201/estimate", headers=A)
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "NOT_FOUND"


def test_admin_can_estimate_any_apartment():
    assert client.get("/api/v1/apartments/apt_201/estimate", headers=ADMIN).status_code == 200


def test_apartment_estimate_season_query():
    mid = client.get("/api/v1/apartments/apt_101/estimate", headers=A).json()["data"]
    high = client.get("/api/v1/apartments/apt_101/estimate?season=high", headers=A).json()["data"]
    assert high["estimatedPrice"] > mid["estimatedPrice"]
    assert client.get("/api/v1/apartments/apt_101/estimate?season=winter", headers=A).status_code == 400
    assert client.get("/api/v1/apartments/apt_101/estimate?foo=1", headers=A).status_code == 400
