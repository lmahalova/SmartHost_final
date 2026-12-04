
"""Shared test setup for SQLite and Telegram alerts."""

import pytest

from app import alerts
from app.database import initialize_database, connect_db, initialize_application


@pytest.fixture(autouse=True)
def no_real_telegram(monkeypatch):
    monkeypatch.setattr(
        alerts,
        "alerter",
        alerts.Alerter(
            alerts.AlertSettings(bot_token=None, chat_id=None)
        )
    )


@pytest.fixture(autouse=True)
def isolated_db(tmp_path, monkeypatch):
    monkeypatch.setenv(
        'SMARTHOST_DB_PATH', str(tmp_path / 'app.db')
    )


@pytest.fixture
def demo_db():
    initialize_application()


@pytest.fixture
def market_db(tmp_path, monkeypatch):
    path = tmp_path / 'market.db'
    monkeypatch.setenv('SMARTHOST_DB_PATH', str(path))
    initialize_application()

    with connect_db(path) as conn:
        for i in range(1, 7):
            conn.execute('''INSERT INTO market_listings
                (id,name,city,property_type,room_type,accommodates,bedrooms,beds,bathrooms,
                 amenities,number_of_reviews,latitude,longitude,price)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
                (i, f'Test listing {i}', 'London', 'Entire rental unit', 'Entire home/apt',
                 4, 2, 2, 1, '["Wifi","Kitchen","Private pool"]', 0, 51.5, -0.1, 100+i))

        conn.execute('''INSERT INTO market_listings
            (id,name,city,property_type,room_type,accommodates,bedrooms,beds,bathrooms,
             amenities,number_of_reviews,latitude,longitude,price)
            VALUES (99,'Other market','Paris','Entire rental unit','Entire home/apt',4,2,2,1,'[]',0,48.8,2.3,500)''')

    return path
