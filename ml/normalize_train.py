"""Compare normalized targets on the existing validation split without changing deployed models."""
import argparse, hashlib, json
from pathlib import Path
import numpy as np
import pandas as pd
import lightgbm as lgb
from .features import prepare, apply_categories, augment, RAW_COLUMNS, CATS


def metrics(y,p):
    p=np.maximum(p,1); e=p-y
    return dict(MAE=float(np.mean(abs(e))), RMSE=float(np.sqrt(np.mean(e**2))), R2=float(1-np.sum(e**2)/np.sum((y-y.mean())**2)), MAPE=float(100*np.mean(abs(e)/y)))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--csv',default='data/raw/airbnb_train.csv')
    parser.add_argument('--splits',default='data/raw/split_ids.json')
    parser.add_argument('--output',default='normalization_experiment')
    parser.add_argument('--iterations',type=int,default=800)
    args=parser.parse_args()
    out=Path(args.output); out.mkdir(parents=True,exist_ok=True)
    meta=json.loads(Path('models/model_metadata.json').read_text()); manifest=json.loads(Path(args.splits).read_text())
    with open(args.csv,'rb') as f: digest=hashlib.file_digest(f,'sha256').hexdigest()
    if digest!=manifest['source_sha256'] or digest!=meta['source_sha256']: raise ValueError('Dataset fingerprint mismatch')
    df=pd.read_csv(args.csv,usecols=['id','price']+RAW_COLUMNS).set_index('id')
    ids=manifest['splits']; all_ids=[i for k in ('train','validation','test') for i in ids[k]]
    if not df.index.is_unique or len(set(all_ids))!=len(all_ids) or set(all_ids)!=set(df.index): raise ValueError('Invalid split partition')
    tr,va=[df.index.get_indexer(ids[k]) for k in ('train','validation')]; y=df.price.to_numpy(dtype=float)
    if not np.isfinite(y).all() or (y<=0).any(): raise ValueError('Invalid targets')
    med=df.iloc[tr].groupby('city').price.median(); scale=df.city.map(med).fillna(float(np.median(y[tr]))).to_numpy()
    (out/'city_medians.json').write_text(med.to_json()); rows=[]
    for kind in ('core','extended'):
        old=meta['models'][kind]; X=apply_categories(prepare(df,kind=='extended'),meta['categories']); Z=augment(X) if old.get('augmented') else X; Z=Z[old['features']]
        baseline=lgb.Booster(model_file=str(Path('models')/old['filename']))
        rows.append(dict(kind=kind,candidate='deployed',**metrics(y[va],baseline.predict(Z.iloc[va],num_threads=4)))); print(rows[-1],flush=True)
        pd.DataFrame(rows).to_csv(out/'validation.csv',index=False)
        for name,target,inverse in [('log',np.log1p(y),lambda p:np.expm1(p)),('city',y/scale,lambda p:p*scale[va])]:
            def eval_original(actual,pred): return 'raw_rmse',metrics(y[va],inverse(pred))['RMSE'],False
            model=lgb.LGBMRegressor(n_estimators=args.iterations,learning_rate=.08,num_leaves=127,min_child_samples=20,reg_lambda=3,random_state=42,n_jobs=4,verbosity=-1,metric='None')
            model.fit(Z.iloc[tr],target[tr],eval_set=[(Z.iloc[va],target[va])],eval_metric=eval_original,categorical_feature=CATS,callbacks=[lgb.early_stopping(40,verbose=False)])
            rows.append(dict(kind=kind,candidate=name,**metrics(y[va],inverse(model.predict(Z.iloc[va]))))); print(rows[-1],flush=True)
            model.booster_.save_model(str(out/f'{kind}_{name}.txt')); pd.DataFrame(rows).to_csv(out/'validation.csv',index=False)
    print('Validation only; existing test set already used in previous development.',flush=True)

if __name__=='__main__': main()
