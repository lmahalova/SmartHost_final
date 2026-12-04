import pytest
from app.database import initialize_database, connect_db


@pytest.fixture
def market_db(tmp_path, monkeypatch):
    path = tmp_path / 'market.db'
    monkeypatch.setenv('SMARTHOST_DB_PATH', str(path))
    initialize_database(path)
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
