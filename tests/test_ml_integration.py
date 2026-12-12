"""Regression checks for the trained model behind the existing API."""
import pytest
from fastapi.testclient import TestClient
from app.main import app
from ml.predict import predict_price

BASE = {"city": "London", "propertyType": "Entire rental unit", "roomType": "Entire home/apt",
        "accommodates": 4, "bedrooms": 2, "beds": 2, "bathrooms": 1, "amenities": ["Wifi", "Kitchen"]}
HEADERS = {"Authorization": "Bearer user-a-token"}

@pytest.mark.parametrize("extra,kind", [({}, "core"), ({"hostIsSuperhost": True}, "extended"),
    ({"numberOfReviews": 50, "reviewScoresRating": 4.8}, "extended")])
def test_endpoint_uses_exported_model(market_db, extra, kind):
    features = dict(BASE, **extra)
    response = TestClient(app).post("/api/v1/estimates", json=features, headers=HEADERS)
    assert response.status_code == 200
    result = response.json()["data"]
    expected = predict_price(features, kind)
    assert result["estimatedPrice"] == round(max(1, expected["estimatedPrice"]))
    assert result["model"]["name"] == expected["modelVersion"]
    assert result["currency"] == "UNVERIFIED"
    assert result["priceStatus"] is None
    assert len(result["comparables"]) == 5
    assert sum(f["impact"] for f in result["factors"]) == pytest.approx(result["estimatedPrice"], abs=0.8)
    for suggestion in result["suggestions"]:
        amended = dict(features, amenities=features["amenities"] + [suggestion["amenity"]])
        delta = max(1, predict_price(amended, kind)["estimatedPrice"]) - max(1, expected["estimatedPrice"])
        assert suggestion["estimatedIncrease"] == round(delta)


def test_case_insensitive_city_and_season(market_db):
    client = TestClient(app)
    response = client.post("/api/v1/estimates", json=dict(BASE, city="lOnDoN", season="high"), headers=HEADERS)
    assert response.status_code == 200
    result = response.json()["data"]
    assert result["estimatedPrice"] == round(predict_price(BASE)["estimatedPrice"] * 1.2)
    assert sum(f["impact"] for f in result["factors"]) == pytest.approx(result["estimatedPrice"], abs=0.8)

@pytest.mark.parametrize('kind', ['core', 'extended'])
@pytest.mark.parametrize('city', ['London', 'Paris', 'New York City', 'Barcelona', 'Toronto'])
def test_amenities_do_not_reduce_estimated_price(kind, city):
    from app.dataset_schema import AMENITIES
    features = dict(BASE, city=city)
    for amenity in AMENITIES:
        without = dict(features, amenities=[a for a in features['amenities'] if a != amenity])
        with_amenity = dict(without, amenities=without['amenities'] + [amenity])
        assert predict_price(with_amenity, kind)['estimatedPrice'] >= predict_price(without, kind)['estimatedPrice'] - 1e-7
