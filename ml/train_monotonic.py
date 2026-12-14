"""Train amenity-monotonic models on the original fixed dataset splits."""
import argparse
import hashlib
import json
from pathlib import Path
import lightgbm as lgb
import numpy as np
import pandas as pd
from .features import CATS, RAW_COLUMNS, apply_categories, augment, prepare


def metrics(y, pred):
    e = pred - y
    return dict(MAE=float(np.abs(e).mean()), RMSE=float(np.sqrt(np.mean(e**2))),
                R2=float(1 - np.sum(e**2)/np.sum((y-y.mean())**2)))


def sensitivity(model, X):
    X = X.sample(n=min(500,len(X)), random_state=42)
    flags = [c for c in X if c.startswith('amenity_') and c != 'amenity_count']
    result = {}
    for c in flags:
        a,b = X.copy(),X.copy()
        a[c],b[c] = 0,1
        a['amenity_count'],b['amenity_count'] = a[flags].sum(axis=1),b[flags].sum(axis=1)
        d = model.predict(b,num_threads=4)-model.predict(a,num_threads=4)
        result[c] = dict(tested=len(d), decreases=int((d < -1e-7).sum()), increases=int((d > 1e-7).sum()), mean_delta=float(d.mean()), min_delta=float(d.min()))
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--csv',default='data/raw/airbnb_train.csv')
    p.add_argument('--splits',default='data/raw/split_ids.json')
    p.add_argument('--baseline',default='models')
    p.add_argument('--output',default='models_monotonic')
    p.add_argument('--iterations',type=int,default=450)
    args=p.parse_args()
    base,out=Path(args.baseline),Path(args.output)
    if base.resolve()==out.resolve(): raise ValueError('Use separate output directory')
    meta=json.loads((base/'model_metadata.json').read_text())
    manifest=json.loads(Path(args.splits).read_text())
    with open(args.csv,'rb') as f: digest=hashlib.file_digest(f,'sha256').hexdigest()
    if digest!=manifest['source_sha256'] or digest!=meta['source_sha256']: raise ValueError('Dataset fingerprint mismatch')
    df=pd.read_csv(args.csv,usecols=['id','price']+RAW_COLUMNS).set_index('id')
    ids=manifest['splits']; all_ids=[i for k in ('train','validation','test') for i in ids[k]]
    if not df.index.is_unique or len(all_ids)!=len(set(all_ids)) or set(all_ids)!=set(df.index): raise ValueError('Invalid split partition')
    tr,va,te=[df.index.get_indexer(ids[k]) for k in ('train','validation','test')]
    y=df.price.to_numpy(dtype=float)
    if not np.isfinite(y).all(): raise ValueError('Nonfinite target')
    out.mkdir(parents=True,exist_ok=True); report={}
    for kind in ('core','extended'):
        old=meta['models'][kind]
        X=apply_categories(prepare(df,kind=='extended'),meta['categories'])
        if old.get('augmented'): X=augment(X)
        X=X[old['features']]
        constraints=[1 if c.startswith('amenity_') else 0 for c in X]
        baseline=lgb.Booster(model_file=str(base/old['filename']))
        report[kind]=dict(baseline_validation=metrics(y[va],baseline.predict(X.iloc[va],num_threads=4)),baseline_test=metrics(y[te],baseline.predict(X.iloc[te],num_threads=4)),baseline_sensitivity=sensitivity(baseline,X.iloc[te]))
        print(kind,'baseline',report[kind]['baseline_validation'],flush=True)
        m=lgb.LGBMRegressor(n_estimators=args.iterations,learning_rate=.08,num_leaves=63,min_child_samples=35,reg_lambda=3,random_state=42,n_jobs=4,verbosity=-1,monotone_constraints=constraints,monotone_constraints_method='intermediate')
        m.fit(X.iloc[tr],y[tr],eval_set=[(X.iloc[va],y[va])],categorical_feature=CATS,callbacks=[lgb.early_stopping(40,verbose=False)])
        b=m.booster_; val=metrics(y[va],b.predict(X.iloc[va],num_threads=4)); test=metrics(y[te],b.predict(X.iloc[te],num_threads=4)); sens=sensitivity(b,X.iloc[te])
        if any(v['decreases'] for v in sens.values()): raise RuntimeError('Monotonicity check failed')
        report[kind].update(validation=val,test=test,sensitivity=sens)
        b.save_model(str(out/old['filename']))
        old.update(iterations=b.current_iteration(),candidate='monotonic_amenities',validation_metrics=val,test_metrics=test,monotone_constraints=constraints)
        print(kind,'constrained',val,test,flush=True)
        (out/'monotonic_report.json').write_text(json.dumps(report,indent=2))
    meta['version']='smarthost-lgbm-v3-monotonic-amenities'
    (out/'model_metadata.json').write_text(json.dumps(meta,indent=2))

if __name__=='__main__': main()
