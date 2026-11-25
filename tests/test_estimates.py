"""Tests for the price estimate endpoints (POST /estimates, GET /apartments/{id}/estimate, GET /options)."""
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.service import store

client = TestClient(app)
A = {"Authorization": "Bearer user-a-token"}
ADMIN = {"Authorization": "Bearer admin-token"}

BASE = {"city": "Baku", "propertyType": "apartment", "guests": 4,
        "bedrooms": 2, "bathrooms": 1, "amenities": ["wifi", "kitchen"]}


@pytest.fixture(autouse=True)
def fresh_store():
    store.reset()
    yield
    store.reset()


def estimate(body, headers=A):
    return client.post("/api/v1/estimates", json=body, headers=headers)


# ------------------------------------------------------------- options ----
def test_options_is_public_and_lists_form_values():
    r = client.get("/api/v1/options")
    assert r.status_code == 200
    data = r.json()["data"]
    assert "apartment" in data["propertyTypes"]
    assert {"value": "pool", "label": "Pool"} in data["amenities"]
    assert data["seasons"] == ["low", "mid", "high"]
    assert "Baku" in data["cities"]


# ------------------------------------------------------ POST /estimates ----
def test_estimate_requires_token():
    r = client.post("/api/v1/estimates", json=BASE)
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "UNAUTHORIZED"


def test_estimate_returns_price_range_comparables_and_factors():
    r = estimate(BASE)
    assert r.status_code == 200
    body = r.json()
    assert body["success"] is True
    d = body["data"]
    assert d["currency"] == "USD"
    assert d["priceRange"]["min"] <= d["estimatedPrice"] <= d["priceRange"]["max"]
    assert len(d["comparables"]) == 5
    assert all(0 < c["similarity"] <= 100 for c in d["comparables"])
    assert d["comparables"][0]["city"] == "Baku"
    assert any(f["feature"] == "city" for f in d["factors"])
    assert d["season"] == "mid"
    assert d["priceStatus"] is None
    assert d["summary"]


def test_estimate_is_deterministic():
    assert estimate(BASE).json()["data"] == estimate(BASE).json()["data"]


def test_what_if_more_bedrooms_or_pool_increases_price():
    base = estimate(BASE).json()["data"]["estimatedPrice"]
    more_rooms = estimate({**BASE, "bedrooms": 3}).json()["data"]["estimatedPrice"]
    with_pool = estimate({**BASE, "amenities": BASE["amenities"] + ["pool"]}).json()["data"]["estimatedPrice"]
    assert more_rooms > base
    assert with_pool > base


def test_season_changes_price():
    low = estimate({**BASE, "season": "low"}).json()["data"]["estimatedPrice"]
    mid = estimate(BASE).json()["data"]["estimatedPrice"]
    high = estimate({**BASE, "season": "high"}).json()["data"]["estimatedPrice"]
    assert low < mid < high


def test_suggestions_exclude_owned_amenities_and_are_sorted():
    d = estimate({**BASE, "amenities": ["pool"]}).json()["data"]
    names = [s["amenity"] for s in d["suggestions"]]
    assert "pool" not in names
    increases = [s["estimatedIncrease"] for s in d["suggestions"]]
    assert increases == sorted(increases, reverse=True)


def test_price_status_compares_current_price():
    d = estimate(BASE).json()["data"]
    assert estimate({**BASE, "nightlyPrice": 5}).json()["data"]["priceStatus"] == "underpriced"
    assert estimate({**BASE, "nightlyPrice": 9000}).json()["data"]["priceStatus"] == "overpriced"
    fair = estimate({**BASE, "nightlyPrice": d["estimatedPrice"]}).json()["data"]
    assert fair["priceStatus"] == "fair"


def test_unknown_city_still_estimates_with_low_confidence():
    d = estimate({**BASE, "city": "Atlantis"}).json()["data"]
    assert d["confidence"] == "low"
    assert d["estimatedPrice"] > 0


def test_estimate_validation_errors_list_every_field():
    r = estimate({"city": "B", "propertyType": "castle", "guests": 0, "bathrooms": True,
                  "amenities": ["jacuzzi"], "season": "winter", "foo": 1})
    assert r.status_code == 400
    err = r.json()["error"]
    assert err["code"] == "VALIDATION_ERROR"
    fields = {d["field"] for d in err["details"]}
    assert {"city", "propertyType", "guests", "bedrooms", "bathrooms",
            "amenities", "season", "foo"} <= fields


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
    assert d["priceStatus"] in ("underpriced", "fair", "overpriced")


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
    bad = client.get("/api/v1/apartments/apt_101/estimate?season=winter", headers=A)
    assert bad.status_code == 400
    unknown = client.get("/api/v1/apartments/apt_101/estimate?foo=1", headers=A)
    assert unknown.status_code == 400


def test_existing_crud_still_works():
    r = client.get("/api/v1/apartments", headers=A)
    assert r.status_code == 200 and r.json()["meta"]["total"] == 3
