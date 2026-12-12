"""Prototype only: labels are simulated, never observed rents."""
import argparse, json
from pathlib import Path
import numpy as np
import pandas as pd
import lightgbm as lgb
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from app.dataset_schema import AMENITIES

ROOT=Path(__file__).resolve().parents[1]
NUMS=['bedrooms','beds','bathrooms','accommodates']
FEATURES=NUMS+[f'amenity_{i}' for i in range(len(AMENITIES))]
# Explicit assumed AZN/night increments, not market measurements.
PREMIUM=np.array([2,3,4,2,2,2,1,3,12,8,1,4,2,1,3,8,1,2,1,1,2],float)

def train(csv):
    data=pd.read_csv(csv,usecols=['seher','price_currency','title','price','Otaq sayı'])
    d=data[(data.seher=='baki')&(data.price_currency=='AZN')&data.title.str.contains(r'(?i)(?:satılır|продаётся)',na=False)&(data.price>0)].copy()
    d=d[d.title.str.contains(r'(?i)(?:yeni tikili|köhnə tikili|новострой|вторич)',na=False)]
    d['rooms']=pd.to_numeric(d['Otaq sayı'],errors='coerce')
    d=d[d.rooms.between(1,6)]
    med=d.groupby('rooms').price.median().reindex(range(1,7)).to_numpy()
    assert np.isfinite(med).all()
    rng=np.random.default_rng(2026); n=40000
    bedrooms=rng.integers(0,6,n); beds=rng.integers(1,11,n); baths=rng.integers(1,7,n)/2; guests=rng.integers(1,13,n)
    flags=rng.binomial(1,.4,(n,len(AMENITIES)))
    X=pd.DataFrame(np.column_stack([bedrooms,beds,baths,guests,flags]),columns=FEATURES)
    # Same historical property-value anchoring for all synthetic examples; equal gross revenue assumption.
    base=med[bedrooms]*.06/(365*.60)
    y=np.maximum(1,base+1.5*beds+4*baths+2*guests+flags@PREMIUM+rng.normal(0,5,n))
    model=lgb.LGBMRegressor(n_estimators=250,learning_rate=.07,num_leaves=31,monotone_constraints=[1]*len(FEATURES),monotone_constraints_method='advanced',verbosity=-1,n_jobs=4,random_state=2026)
    model.fit(X.iloc[:32000],y[:32000]); test=X.iloc[32000:]; p=model.predict(test)
    failures=0; changed=0
    for i in range(len(AMENITIES)):
        a=test.iloc[:200].copy(); b=a.copy(); a.iloc[:,4+i]=0; b.iloc[:,4+i]=1
        delta=model.predict(b)-model.predict(a); failures+=int((delta< -1e-8).sum()); changed+=int((delta>.01).sum())
    report={'synthetic':True,'source_sale_records':len(d),'historical_sale_medians_azn':dict(zip(map(str,range(1,7)),med.tolist())),'train_rows':32000,'test_rows':8000,'synthetic_mae':mean_absolute_error(y[32000:],p),'synthetic_rmse':mean_squared_error(y[32000:],p)**.5,'synthetic_r2':r2_score(y[32000:],p),'amenity_tests':4200,'negative_changes':failures,'positive_changes':changed,'assumed_yield':.06,'assumed_occupancy':.60,'amenity_premiums_assumed':dict(zip(AMENITIES,PREMIUM.tolist()))}
    (ROOT/'models').mkdir(exist_ok=True); model.booster_.save_model(str(ROOT/'models/price_baku_synthetic.txt')); (ROOT/'models/baku_synthetic_report.json').write_text(json.dumps(report,indent=2)); print(json.dumps(report,indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('csv'); train(p.parse_args().csv)
