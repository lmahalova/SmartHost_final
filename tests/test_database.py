import sqlite3

import pytest

from app.database import connect_db, database_path, initialize_database


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "data" / "test.db"
    initialize_database(path)
    return path


def add_user(conn):
    conn.execute("INSERT INTO users VALUES (?, ?, ?, ?, ?)",
                 ("user-a", "Host A", "a@example.test", "test-hash", "host"))


def test_schema_and_indexes(db):
    with connect_db(db) as conn:
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert tables == {"users", "apartments", "market_listings", "price_estimates", "sessions", "app_metadata"}
        assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert any(r[1] == "idx_market_location_type" for r in conn.execute("PRAGMA index_list(market_listings)"))


def test_reinitialize_preserves_data(db):
    with connect_db(db) as conn:
        add_user(conn)
    initialize_database(db)
    with connect_db(db) as conn:
        assert conn.execute("SELECT name FROM users").fetchone()["name"] == "Host A"


def test_foreign_keys_and_rollback(db):
    with pytest.raises(sqlite3.IntegrityError):
        with connect_db(db) as conn:
            add_user(conn)
            conn.execute("""INSERT INTO price_estimates
                (user_id, input_json, estimated_price, lower_bound, upper_bound, currency, model_version)
                VALUES ('missing-user', '{}', 100, 80, 120, 'USD', 'test')""")
    with connect_db(db) as conn:
        assert conn.execute("SELECT count(*) FROM users").fetchone()[0] == 0


def test_market_listing_preserves_missing_values(db):
    with connect_db(db) as conn:
        conn.execute("""INSERT INTO market_listings
            (id, name, city, property_type, room_type, accommodates, amenities,
             number_of_reviews, latitude, longitude, price)
            VALUES (123, 'Studio', 'London', 'Entire rental unit', 'Entire home/apt',
                    2, '["Wifi"]', 0, 51.5, -0.1, 100)""")
        row = conn.execute("SELECT * FROM market_listings").fetchone()
        assert row['bedrooms'] is None and row['review_scores_rating'] is None
        assert row['host_is_superhost'] is None and row['price'] == 100


def test_database_path_override(tmp_path, monkeypatch):
    path = tmp_path / "custom.db"
    monkeypatch.setenv("SMARTHOST_DB_PATH", str(path))
    initialize_database()
    assert database_path() == path and path.is_file()
