"""Tests for saved estimates (POST/GET/DELETE /saved-estimates, table price_estimates)."""
import pytest
from fastapi.testclient import TestClient

from app.database import connect_db
from app.main import app

client = TestClient(app)
A = {"Authorization": "Bearer user-a-token"}
B = {"Authorization": "Bearer user-b-token"}
GUEST = {"Authorization": "Bearer guest-token"}
ADMIN = {"Authorization": "Bearer admin-token"}
URL = "/api/v1/saved-estimates"

BASE = {"city": "London", "propertyType": "Entire rental unit", "roomType": "Entire home/apt",
        "accommodates": 4, "bedrooms": 2, "beds": 2, "bathrooms": 1, "amenities": ["Wifi", "Kitchen"]}


@pytest.fixture(autouse=True)
def db(market_db):
    yield


def save(body=BASE, headers=A):
    return client.post(URL, json=body, headers=headers)


def rows():
    with connect_db() as conn:
        return conn.execute("SELECT user_id, apartment_id, estimated_price FROM price_estimates").fetchall()


def test_save_returns_201_with_location_and_writes_the_table():
    r = save({**BASE, "season": "high"})
    assert r.status_code == 201
    item = r.json()["data"]
    assert r.headers["Location"] == f"/api/v1/saved-estimates/{item['id']}"
    assert item["userId"] == "user-a" and item["season"] == "high" and item["apartmentId"] is None
    assert item["input"]["city"] == "London"
    assert item["priceRange"]["min"] <= item["estimatedPrice"] <= item["priceRange"]["max"]
    assert item["createdAt"].endswith("Z")
    assert [tuple(r) for r in rows()] == [("user-a", None, item["estimatedPrice"])]


def test_saved_price_matches_the_live_estimate():
    live = client.post("/api/v1/estimates", json=BASE, headers=A).json()["data"]["estimatedPrice"]
    assert save().json()["data"]["estimatedPrice"] == live


def test_live_estimates_are_not_saved():
    client.post("/api/v1/estimates", json=BASE, headers=A)
    assert rows() == []


def test_save_for_own_apartment_and_not_for_another_hosts():
    assert save({**BASE, "apartmentId": "apt_101"}).json()["data"]["apartmentId"] == "apt_101"
    r = save({**BASE, "apartmentId": "apt_201"})       # Host B's apartment
    assert r.status_code == 404
    assert len(rows()) == 1


def test_invalid_input_is_rejected_and_nothing_is_saved():
    r = save({**BASE, "accommodates": 0})
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "VALIDATION_ERROR"
    assert rows() == []


def test_guest_cannot_save_or_list_and_missing_token_is_401():
    assert save(headers=GUEST).status_code == 403
    assert client.get(URL, headers=GUEST).status_code == 403
    assert client.post(URL, json=BASE).status_code == 401


def test_hosts_see_only_their_own_and_admin_sees_all():
    a_id = save().json()["data"]["id"]
    b_id = save(headers=B).json()["data"]["id"]
    assert [i["id"] for i in client.get(URL, headers=A).json()["data"]] == [a_id]
    assert client.get(f"{URL}/{b_id}", headers=A).status_code == 404
    listed = client.get(URL, headers=ADMIN).json()
    assert [i["id"] for i in listed["data"]] == [b_id, a_id] and listed["meta"]["total"] == 2


def test_delete_own_estimate_but_not_another_hosts():
    a_id = save().json()["data"]["id"]
    assert client.delete(f"{URL}/{a_id}", headers=B).status_code == 404
    assert client.delete(f"{URL}/{a_id}", headers=A).status_code == 200
    assert client.get(f"{URL}/{a_id}", headers=A).status_code == 404
    assert client.delete(f"{URL}/abc", headers=A).status_code == 404


def test_deleting_the_apartment_keeps_the_saved_estimate():
    item = save({**BASE, "apartmentId": "apt_101"}).json()["data"]
    assert client.delete("/api/v1/apartments/apt_101", headers=A).status_code == 200
    kept = client.get(f"{URL}/{item['id']}", headers=A).json()["data"]
    assert kept["apartmentId"] is None and kept["estimatedPrice"] == item["estimatedPrice"]
