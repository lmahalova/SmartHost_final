"""Regression tests for the real dataset catalogue and compatible baseline."""
from fastapi.testclient import TestClient
from app.dataset_schema import CITIES, PROPERTY_TYPES, PROPERTY_TYPES_BY_ROOM, normalize_amenities, to_dataset_row
from app.main import app

client = TestClient(app)


def test_real_categories():
    assert len(CITIES) == 108
    assert len(PROPERTY_TYPES) == 136
    assert 'Baku' not in CITIES
    assert 'London' in CITIES
    assert 'Lighthouse' in PROPERTY_TYPES_BY_ROOM['Entire home/apt']
    options = client.get('/api/v1/options').json()['data']
    assert options['datasetCities'] == list(CITIES)
    assert options['propertyTypesByRoom'] == PROPERTY_TYPES_BY_ROOM


def test_amenity_normalization():
    assert normalize_amenities('["Wifi", "Private pool", "Shared pool", "Pool view", "Central heating"]') == ['Wifi', 'Heating', 'Pool']
    assert normalize_amenities(['Pool view']) == []
    assert to_dataset_row({'hostIsSuperhost': None})['host_is_superhost'] is None


def test_extended_features_do_not_break_estimator(market_db):
    body = {'city': 'London', 'propertyType': 'Lighthouse', 'roomType': 'Entire home/apt',
            'accommodates': 16, 'bedrooms': 50, 'beds': 121, 'bathrooms': 50,
            'amenities': ['Hot water', 'Dishwasher'], 'hostIsSuperhost': None}
    response = client.post('/api/v1/estimates', json=body, headers={'Authorization': 'Bearer user-a-token'})
    assert response.status_code == 200
    data = response.json()['data']
    assert data['confidence'] == 'low'
    assert data['modelInput']['host_is_superhost'] is None
    assert 'Hot water' in data['modelInput']['amenities']
