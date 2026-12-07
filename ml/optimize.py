import argparse,json,hashlib
from pathlib import Path
import numpy as np,pandas as pd,lightgbm as lgb
from .features import prepare,apply_categories,RAW_COLUMNS,CATS
from .train import metrics

from .features import augment

def main():
    p=argparse.ArgumentParser(); p.add_argument('--csv',default='data/raw/airbnb_train.csv'); p.add_argument('--splits',default='data/raw/split_ids.json'); p.add_argument('--baseline',default='models'); p.add_argument('--output',default='models_v2'); args=p.parse_args()
    base=Path(args.baseline); out=Path(args.output); out.mkdir(parents=True,exist_ok=True)
    meta=json.loads((base/'model_metadata.json').read_text()); manifest=json.loads(Path(args.splits).read_text())
    with open(args.csv,'rb') as f: digest=hashlib.file_digest(f,'sha256').hexdigest()
    assert digest==manifest['source_sha256']==meta['source_sha256']
    df=pd.read_csv(args.csv,usecols=['id','price']+RAW_COLUMNS).set_index('id'); ids=manifest['splits']; all_ids=[i for k in ('train','validation','test') for i in ids[k]]; assert df.index.is_unique and len(set(all_ids))==len(all_ids) and set(all_ids)==set(df.index)
    tr,va,te=[df.index.get_indexer(ids[k]) for k in ('train','validation','test')]; y=df.price.to_numpy(); rows=[]
    for kind in ('core','extended'):
        X=apply_categories(prepare(df,kind=='extended'),meta['categories']); Z=augment(X)
        old=meta['models'][kind]; b=lgb.Booster(model_file=str(base/old['filename'])); pv=b.predict(X,num_threads=4); score=metrics(y[va],pv[va]); rows.append(dict(kind=kind,candidate='v1',**score)); best=(score['RMSE'],b,X,False,'v1',pv)
        print(kind,'v1',score,flush=True)
        for name,leaves,child,lr,reg in [('wide',127,20,.08,3),('regularized',63,50,.08,5)]:
            m=lgb.LGBMRegressor(n_estimators=800,learning_rate=lr,num_leaves=leaves,min_child_samples=child,reg_lambda=reg,random_state=42,n_jobs=4,verbosity=-1)
            m.fit(Z.iloc[tr],y[tr],eval_set=[(Z.iloc[va],y[va])],categorical_feature=CATS,callbacks=[lgb.early_stopping(50,verbose=False)])
            pred=m.predict(Z); s=metrics(y[va],pred[va]); rows.append(dict(kind=kind,candidate=name,**s)); print(kind,name,s,m.best_iteration_,flush=True)
            if s['RMSE']<best[0]: best=(s['RMSE'],m.booster_,Z,True,name,pred)
        _,model,frame,aug,name,pred=best
        filename=f'price_{kind}.txt'; model.save_model(str(out/filename)); old.update(filename=filename,features=list(frame.columns),iterations=model.current_iteration(),candidate=name,augmented=aug,validation_metrics=metrics(y[va],pred[va]),test_metrics=metrics(y[te],pred[te])); print('SELECTED',kind,name,old['test_metrics'],flush=True)
        pd.DataFrame(rows).to_csv(out/'optimization_validation.csv',index=False)
        meta['version']='smarthost-lgbm-v2'; (out/'model_metadata.json').write_text(json.dumps(meta,indent=2))
if __name__=='__main__': main()
