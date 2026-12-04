"""Tests for registration, login and host / user (guest) permissions."""
import pytest
from fastapi.testclient import TestClient

from app.accounts import accounts
from app.main import app
from app.service import store

client = TestClient(app)
GUEST = {"Authorization": "Bearer guest-token"}
HOST_A = {"Authorization": "Bearer user-a-token"}

APT = {"title": "Guest attempt", "city": "Baku", "propertyType": "Entire rental unit",
       "roomType": "Entire home/apt", "accommodates": 2, "bedrooms": 1, "beds": 1, "bathrooms": 1}
FEATURES = {k: v for k, v in APT.items() if k != "title"}


@pytest.fixture(autouse=True)
def fresh_state(demo_db):
    yield


def register(name="Aysel", email="aysel@example.com", password="secret123", role="host"):
    return client.post("/api/v1/auth/register",
                       json={"name": name, "email": email, "password": password, "role": role})


def bearer(response):
    return {"Authorization": f"Bearer {response.json()['data']['token']}"}


# --------------------------------------------------------------- register ----
def test_register_returns_account_and_token_without_password():
    r = register()
    assert r.status_code == 201
    data = r.json()["data"]
    assert data["user"] == {"id": data["user"]["id"], "name": "Aysel",
                            "email": "aysel@example.com", "role": "host"}
    assert data["token"]
    assert "password" not in r.text and "passwordHash" not in r.text


def test_register_duplicate_email_conflict_is_case_insensitive():
    register()
    r = register(email="AYSEL@example.com")
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "CONFLICT"


def test_register_validation_errors():
    r = client.post("/api/v1/auth/register",
                    json={"name": "A", "email": "not-an-email", "password": "short", "role": "admin", "x": 1})
    assert r.status_code == 400
    fields = {d["field"] for d in r.json()["error"]["details"]}
    assert fields == {"name", "email", "password", "role", "x"}


def test_password_needs_letters_and_numbers():
    r = register(password="onlyletters")
    assert r.status_code == 400
    assert r.json()["error"]["details"][0]["field"] == "password"


# ------------------------------------------------------------------ login ----
def test_login_and_me():
    register(role="user")
    r = client.post("/api/v1/auth/login", json={"email": "Aysel@Example.com", "password": "secret123"})
    assert r.status_code == 200
    me = client.get("/api/v1/auth/me", headers=bearer(r))
    assert me.status_code == 200
    assert me.json()["data"]["role"] == "user"


def test_demo_accounts_can_log_in():
    r = client.post("/api/v1/auth/login", json={"email": "host.a@smarthost.test", "password": "demo1234"})
    assert r.status_code == 200
    assert r.json()["data"]["user"]["id"] == "user-a"


def test_wrong_password_and_unknown_email_give_same_401():
    register()
    wrong = client.post("/api/v1/auth/login", json={"email": "aysel@example.com", "password": "nope12345"})
    unknown = client.post("/api/v1/auth/login", json={"email": "nobody@example.com", "password": "nope12345"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json()["error"]["message"] == unknown.json()["error"]["message"]


def test_login_requires_fields():
    r = client.post("/api/v1/auth/login", json={})
    assert r.status_code == 400
    assert {d["field"] for d in r.json()["error"]["details"]} == {"email", "password"}


def test_logout_invalidates_session_token():
    headers = bearer(register())
    assert client.post("/api/v1/auth/logout", headers=headers).status_code == 200
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401


def test_me_requires_token():
    assert client.get("/api/v1/auth/me").status_code == 401


# --------------------------------------------------------- guest (user) ----
def test_guest_sees_all_apartments_and_their_estimates(market_db):
    from app.database import connect_db
    with connect_db() as conn:
        conn.execute("UPDATE apartments SET city = 'London' WHERE id = 'apt_201'")
    r = client.get("/api/v1/apartments", headers=GUEST)
    assert r.status_code == 200
    assert r.json()["meta"]["total"] == 6
    assert client.get("/api/v1/apartments/apt_201", headers=GUEST).status_code == 200
    est = client.get("/api/v1/apartments/apt_201/estimate", headers=GUEST)
    assert est.status_code == 200 and est.json()["data"]["currentPrice"] == 110.0


def test_guest_can_filter_by_owner():
    r = client.get("/api/v1/apartments?ownerId=user-b", headers=GUEST)
    assert r.status_code == 200 and r.json()["meta"]["total"] == 2


def test_guest_cannot_create_update_delete_or_use_estimator():
    assert client.post("/api/v1/apartments", json=APT, headers=GUEST).status_code == 403
    assert client.put("/api/v1/apartments/apt_101", json=APT, headers=GUEST).status_code == 403
    assert client.delete("/api/v1/apartments/apt_101", headers=GUEST).status_code == 403
    assert client.post("/api/v1/estimates", json=FEATURES, headers=GUEST).status_code == 403
    assert client.get("/api/v1/apartments/apt_101", headers=HOST_A).status_code == 200  # untouched


def test_guest_write_to_missing_apartment_is_still_403():
    assert client.delete("/api/v1/apartments/apt_999", headers=GUEST).status_code == 403


def test_registered_guest_is_read_only():
    headers = bearer(register(role="user"))
    assert client.get("/api/v1/apartments", headers=headers).json()["meta"]["total"] == 6
    assert client.post("/api/v1/apartments", json=APT, headers=headers).status_code == 403


# ------------------------------------------------------------------ hosts ----
def test_new_host_manages_only_own_apartments(market_db):
    headers = bearer(register())
    assert client.get("/api/v1/apartments", headers=headers).json()["meta"]["total"] == 0

    created = client.post("/api/v1/apartments", json={**APT, "title": "My flat"}, headers=headers)
    assert created.status_code == 201
    apt_id = created.json()["data"]["id"]
    assert client.get("/api/v1/apartments", headers=headers).json()["meta"]["total"] == 1
    assert client.put(f"/api/v1/apartments/{apt_id}", json={**APT, "title": "My flat 2"},
                      headers=headers).status_code == 200
    assert client.post("/api/v1/estimates", json={**FEATURES, "city": "London"}, headers=headers).status_code == 200

    # other hosts' apartments stay hidden and cannot be changed
    assert client.get("/api/v1/apartments/apt_101", headers=headers).status_code == 404
    assert client.put("/api/v1/apartments/apt_101", json=APT, headers=headers).status_code == 404
    assert client.delete("/api/v1/apartments/apt_101", headers=headers).status_code == 404
    assert client.get(f"/api/v1/apartments/{apt_id}", headers=HOST_A).status_code == 404

    assert client.delete(f"/api/v1/apartments/{apt_id}", headers=headers).status_code == 200


def test_host_cannot_filter_by_another_owner():
    assert client.get("/api/v1/apartments?ownerId=user-b", headers=HOST_A).status_code == 403
