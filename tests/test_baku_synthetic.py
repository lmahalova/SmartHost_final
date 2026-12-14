from app.baku import estimate_baku
from app.dataset_schema import AMENITIES

def test_baku_synthetic():
    f=dict(city='Baku',roomType='Entire home/apt',propertyType='Entire rental unit',bedrooms=1,beds=2,bathrooms=1,accommodates=3,amenities=[])
    a=estimate_baku(f)
    assert a['currency']=='AZN' and a['model']['name']=='baku-synthetic-v1' and not a['comparables']
    for amenity in AMENITIES:
        assert estimate_baku(dict(f,amenities=[amenity]))['estimatedPrice']>=a['estimatedPrice']
    assert estimate_baku(dict(f,bedrooms=2))['estimatedPrice']>a['estimatedPrice']
