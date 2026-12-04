import pytest
from app.database import connect_db, initialize_database
from app.errors import ApiError
from app.market_data import market_candidates


def test_real_sqlite_mapping_and_city_filter(market_db):
    rows = market_candidates('lOnDoN')
    assert len(rows) == 6
    assert rows[0]['id'] == 'mkt_1'
    assert rows[0]['nightlyPrice'] == 101
    assert rows[0]['amenities'] == ['Wifi', 'Kitchen', 'Pool']
    assert rows[0]['hostIsSuperhost'] is None
    assert all(r['city'] == 'London' for r in rows)


def test_missing_counts_not_used_in_baseline(market_db):
    with connect_db(market_db) as conn:
        conn.execute('UPDATE market_listings SET bedrooms=NULL WHERE id=1')
    assert len(market_candidates('London')) == 5


def test_empty_database_reports_error(tmp_path, monkeypatch):
    path = tmp_path / 'empty.db'
    monkeypatch.setenv('SMARTHOST_DB_PATH', str(path))
    initialize_database(path)
    with pytest.raises(ApiError, match='empty'):
        market_candidates('London')


def test_missing_database_reports_error(tmp_path, monkeypatch):
    path = tmp_path / 'missing.db'
    monkeypatch.setenv('SMARTHOST_DB_PATH', str(path))
    with pytest.raises(ApiError, match='not initialized'):
        market_candidates('London')
    assert not path.exists()


def test_estimator_returns_database_prices(market_db):
    from app.pricing import estimate, validate_estimate_input
    features = validate_estimate_input(dict(city='London', propertyType='Entire rental unit',
        roomType='Entire home/apt', accommodates=4, bedrooms=2, beds=2, bathrooms=1,
        amenities=['Wifi', 'Kitchen']))
    result = estimate(features)
    assert len(result['comparables']) == 5
    with connect_db(market_db) as conn:
        prices = dict(conn.execute('SELECT id, price FROM market_listings').fetchall())
    assert all(c['nightlyPrice'] == prices[int(c['id'].split('_')[1])] for c in result['comparables'])
    assert all(c['city'] == 'London' for c in result['comparables'])
    assert result['currency'] == 'UNVERIFIED'
