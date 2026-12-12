"""Baku synthetic rental demo; never a validated market estimate."""
from functools import lru_cache
from pathlib import Path
import lightgbm as lgb
import numpy as np
from .dataset_schema import AMENITIES
from .errors import ApiError


def is_baku(city):
    return city.strip().casefold() in {'baku','bakı','baki','баку'}

@lru_cache(maxsize=1)
def load_baku_model():
    return lgb.Booster(model_file=str(Path(__file__).resolve().parents[1]/'models'/'price_baku_synthetic.txt'))


def estimate_baku(features):
    if features['roomType'] != 'Entire home/apt' or features['propertyType'] not in {'Entire rental unit','Entire condo','Entire serviced apartment','Entire home/apt'}:
        raise ApiError('VALIDATION_ERROR','Baku demo supports entire apartments only. Select Entire home/apt and Entire rental unit.')
    keys=['bedrooms','beds','bathrooms','accommodates']
    bounds=[(0,5),(1,10),(.5,3),(1,12)]
    vals=[features[k] for k in keys]
    for k,v,(lo,hi) in zip(keys,vals,bounds):
        if not lo<=v<=hi:
            raise ApiError('VALIDATION_ERROR',f'Baku synthetic model supports {k} between {lo} and {hi}.')
    active=set(features.get('amenities',[])); row=np.array(vals+[int(a in active) for a in AMENITIES],dtype=float)
    model=load_baku_model(); raw=float(model.predict(row.reshape(1,-1),num_threads=1)[0]); price=round(raw)
    factors=[]
    # Local counterfactuals, not causal effects or additive SHAP values.
    for i,a in enumerate(AMENITIES):
        if a in active:
            other=row.copy(); other[4+i]=0
            factors.append({'feature':'amenity:'+a,'label':a+' (simulated effect)','impact':round(raw-float(model.predict(other.reshape(1,-1),num_threads=1)[0]),2)})
    factors.sort(key=lambda x:-x['impact'])
    return {'estimatedPrice':price,'currency':'AZN','currencyVerified':False,'priceRange':{'min':max(1,round(price*.75)),'max':round(price*1.25)},'season':features.get('season','mid'),'confidence':'low','factors':factors,'comparables':[],'suggestions':[], 'summary':f'Baku synthetic demo: {price} AZN/night. Trained on simulated rent labels anchored to historical 2021 sale medians, with assumed amenity premiums, 6% yield and 60% occupancy. Not a market estimate. Apartment subtype, season and review fields are not modeled.', 'model':{'name':'baku-synthetic-v1','note':'Synthetic training labels only. Range is an illustrative ±25% scenario, not a validated prediction interval. Amenity effects are simulated, not observed. No real rental comparables.'},'input':dict(features),'modelInput':dict(zip(keys+[f'amenity_{a}' for a in AMENITIES],row.tolist())),'currentPrice':None,'priceStatus':None}
