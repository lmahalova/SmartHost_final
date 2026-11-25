"""Tests for apartment CRUD with the dataset-aligned listing features."""
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.service import store

client = TestClient(app)
A = {"Authorization": "Bearer user-a-token"}
B = {"Authorization": "Bearer user-b-token"}

NEW = {"title": "Balcony studio", "city": "Baku", "propertyType": "Entire rental unit",
       "roomType": "Entire home/apt", "accommodates": 2, "bedrooms": 0, "beds": 1, "bathrooms": 1,
       "amenities": ["Wifi", "Patio or balcony"], "nightlyPrice": 52.5}


@pytest.fixture(autouse=True)
def fresh_store():
    store.reset()
    yield
    store.reset()


def test_list_own_apartments():
    r = client.get("/api/v1/apartments", headers=A)
    assert r.status_code == 200
    assert r.json()["meta"]["total"] == 3
    assert all(a["ownerId"] == "user-a" for a in r.json()["data"])


def test_create_fills_optional_feature_defaults():
    r = client.post("/api/v1/apartments", json=NEW, headers=A)
    assert r.status_code == 201
    d = r.json()["data"]
    assert d["ownerId"] == "user-a"
    assert d["bathrooms"] == 1.0
    assert d["hostIsSuperhost"] is False and d["numberOfReviews"] == 0
    assert d["reviewScoresRating"] is None and d["latitude"] is None
    assert r.headers["Location"] == f"/api/v1/apartments/{d['id']}"


def test_create_rejects_old_field_names_and_values():
    body = {**NEW, "guests": 2, "propertyType": "studio", "amenities": ["wifi"]}
    body.pop("accommodates")
    r = client.post("/api/v1/apartments", json=body, headers=A)
    assert r.status_code == 400
    fields = {d["field"] for d in r.json()["error"]["details"]}
    assert {"guests", "accommodates", "propertyType", "amenities"} <= fields


def test_update_replaces_apartment():
    body = {**NEW, "title": "Sunny flat (renovated)", "hostIsSuperhost": True,
            "numberOfReviews": 10, "reviewScoresRating": 4.9}
    r = client.put("/api/v1/apartments/apt_101", json=body, headers=A)
    assert r.status_code == 200
    d = r.json()["data"]
    assert d["title"] == "Sunny flat (renovated)" and d["hostIsSuperhost"] is True
    assert d["createdAt"] == "2026-10-01T09:00:00Z"


def test_duplicate_title_conflict():
    r = client.post("/api/v1/apartments", json={**NEW, "title": "cosy studio by the boulevard"}, headers=A)
    assert r.status_code == 409


def test_other_users_apartment_is_not_found():
    assert client.get("/api/v1/apartments/apt_101", headers=B).status_code == 404
    assert client.delete("/api/v1/apartments/apt_101", headers=B).status_code == 404


def test_filters_by_room_type_and_min_accommodates():
    r = client.get("/api/v1/apartments", params={"roomType": "Entire home/apt", "minAccommodates": 4}, headers=A)
    assert r.status_code == 200
    assert {a["id"] for a in r.json()["data"]} == {"apt_101", "apt_103"}
    assert client.get("/api/v1/apartments?minGuests=2", headers=A).status_code == 400
    assert client.get("/api/v1/apartments?roomType=Entire", headers=A).status_code == 400


def test_delete_apartment():
    assert client.delete("/api/v1/apartments/apt_102", headers=A).status_code == 200
    assert client.get("/api/v1/apartments/apt_102", headers=A).status_code == 404
