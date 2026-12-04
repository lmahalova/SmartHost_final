"""Persistence and non-destructive startup regression tests."""
import hashlib

from fastapi.testclient import TestClient

from app.database import connect_db, initialize_application, initialize_database
from app.main import app

REGISTER = {"name": "New Host", "email": "new@example.test", "password": "secret123", "role": "host"}
APT = {"title": "Persistent flat", "city": "London", "propertyType": "Entire rental unit",
       "roomType": "Entire home/apt", "accommodates": 2, "bedrooms": 1, "beds": 1,
       "bathrooms": 1.5, "amenities": ["Wifi", "Kitchen"], "hostIsSuperhost": None}
HOST_A = {"Authorization": "Bearer user-a-token"}


def test_account_session_and_apartment_survive_restart():
    with TestClient(app) as client:
        r = client.post('/api/v1/auth/register', json=REGISTER)
        assert r.status_code == 201
        user = r.json()['data']['user']
        headers = {'Authorization': 'Bearer ' + r.json()['data']['token']}
        created = client.post('/api/v1/apartments', json=APT, headers=headers)
        assert created.status_code == 201
        item = created.json()['data']
    with TestClient(app) as client:
        assert client.get('/api/v1/auth/me', headers=headers).json()['data'] == user
        url = '/api/v1/apartments/' + item['id']
        assert client.get(url, headers=headers).json()['data'] == item
        assert client.get(url, headers=HOST_A).status_code == 404
        assert client.put(url, json={**APT, 'title': 'Updated flat'}, headers=headers).status_code == 200
        assert client.post('/api/v1/auth/login', json={'email': REGISTER['email'], 'password': REGISTER['password']}).status_code == 200
    with TestClient(app) as client:
        assert client.get(url, headers=headers).json()['data']['title'] == 'Updated flat'
        assert client.delete(url, headers=headers).status_code == 200
    with TestClient(app) as client:
        assert client.get(url, headers=headers).status_code == 404


def test_demo_seed_does_not_restore_deleted_apartment():
    with TestClient(app) as client:
        assert client.delete('/api/v1/apartments/apt_102', headers=HOST_A).status_code == 200
    with TestClient(app) as client:
        assert client.get('/api/v1/apartments/apt_102', headers=HOST_A).status_code == 404
        assert client.get('/api/v1/apartments', headers=HOST_A).json()['meta']['total'] == 2


def test_tokens_are_hashed_and_logout_persists():
    with TestClient(app) as client:
        data = client.post('/api/v1/auth/register', json=REGISTER).json()['data']
        token = data['token']
        headers = {'Authorization': 'Bearer ' + token}
        with connect_db() as conn:
            row = conn.execute('SELECT * FROM sessions').fetchone()
            assert row['token_hash'] == hashlib.sha256(token.encode()).hexdigest()
            assert row['token_hash'] != token
            stored = conn.execute('SELECT password_hash FROM users WHERE id = ?', (data['user']['id'],)).fetchone()[0]
            assert stored.startswith('pbkdf2_sha256$') and REGISTER['password'] not in stored
        assert client.post('/api/v1/auth/logout', headers=headers).status_code == 200
    with TestClient(app) as client:
        assert client.get('/api/v1/auth/me', headers=headers).status_code == 401


def test_expired_session_is_rejected():
    with TestClient(app) as client:
        token = client.post('/api/v1/auth/register', json=REGISTER).json()['data']['token']
        with connect_db() as conn:
            conn.execute('UPDATE sessions SET expires_at = 0')
        assert client.get('/api/v1/auth/me', headers={'Authorization': 'Bearer ' + token}).status_code == 401


def test_upgrade_preserves_market_records(market_db):
    with connect_db() as conn:
        # Simulate the Commit 05 schema, where the two new tables did not exist.
        conn.execute('DROP TABLE sessions')
        conn.execute('DROP TABLE app_metadata')
        before = [tuple(r) for r in conn.execute('SELECT * FROM market_listings ORDER BY id')]
    initialize_application()
    initialize_application()
    with connect_db() as conn:
        assert before == [tuple(r) for r in conn.execute('SELECT * FROM market_listings ORDER BY id')]
        assert conn.execute('SELECT COUNT(*) FROM users').fetchone()[0] == 4
        assert conn.execute('SELECT COUNT(*) FROM apartments').fetchone()[0] == 6
        assert conn.execute('PRAGMA foreign_key_check').fetchall() == []
