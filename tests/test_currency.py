from app.currency import inferred_currency
from app.dataset_schema import CITIES
from fastapi.testclient import TestClient
from app.main import app


def test_currency_mapping():
    assert inferred_currency('lOnDoN') == 'GBP'
    assert inferred_currency('Paris') == 'EUR'
    assert inferred_currency('Bangkok') == 'THB'
    assert inferred_currency('New York City') == 'USD'
    assert inferred_currency('Cambridge') is None
    assert inferred_currency('Unknown') is None
    assert inferred_currency(None) is None


def test_all_locations_mapped_or_explicitly_ambiguous():
    assert {c for c in CITIES if inferred_currency(c) is None} == {'Albany', 'Cambridge', 'Victoria'}


def test_estimate_currency_is_only_inferred(market_db):
    payload = dict(city='London', propertyType='Entire rental unit', roomType='Entire home/apt', accommodates=4, bedrooms=2, beds=2, bathrooms=1, amenities=['Wifi'], nightlyPrice=100)
    r=TestClient(app).post('/api/v1/estimates',json=payload,headers={'Authorization':'Bearer user-a-token'})
    assert r.status_code == 200
    data=r.json()['data']
    assert data['inferredCurrency']=='GBP'
    assert data['currency']=='UNVERIFIED'
    assert data['currencyVerified'] is False
    assert data['priceStatus'] is None
