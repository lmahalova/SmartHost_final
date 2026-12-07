"""Reproduce the validation comparison and export the selected LightGBM models."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd
import lightgbm as lgb
from catboost import CatBoostRegressor
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
from sklearn.linear_model import Ridge
from sklearn.dummy import DummyRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from .features import CATS, RAW_COLUMNS, prepare, apply_categories

def metrics(y,p):
    return {"MAE":float(mean_absolute_error(y,p)),
            "RMSE":float(mean_squared_error(y,p)**.5),
            "R2":float(r2_score(y,p))}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--csv",default="data/raw/airbnb_train.csv")
    parser.add_argument("--splits",default="data/raw/split_ids.json")
    parser.add_argument("--output",default="models")
    args=parser.parse_args()
    manifest=json.loads(Path(args.splits).read_text())
    with open(args.csv,"rb") as f:
        digest=hashlib.file_digest(f,"sha256").hexdigest()
    if digest!=manifest["source_sha256"]:
        raise ValueError("CSV fingerprint does not match the split manifest")
    df=pd.read_csv(args.csv,usecols=["id","price"]+RAW_COLUMNS).set_index("id")
    splits=manifest["splits"]
    all_ids=[i for k in ("train","validation","test") for i in splits[k]]
    if not df.index.is_unique or len(all_ids)!=len(set(all_ids)) or set(all_ids)!=set(df.index):
        raise ValueError("Split IDs are not a disjoint partition of the training CSV")
    tr,va,te=[df.index.get_indexer(splits[k]) for k in ("train","validation","test")]
    y=df.price.to_numpy()
    if not np.isfinite(y).all():
        raise ValueError("Nonfinite target values")
    results=[]
    candidates={}
    frames={}
    cats=None
    for kind in ("core","extended"):
        X=prepare(df,kind=="extended")
        if cats is None:
            cats={c:sorted(X.iloc[tr][c].unique()) for c in CATS}
        XL=apply_categories(X,cats)
        frames[kind]=XL
        if kind=="core":
            for strategy in ("mean","median"):
                model=DummyRegressor(strategy=strategy).fit(X.iloc[tr],y[tr])
                results.append({"model":"Dummy "+strategy,"features":kind,**metrics(y[va],model.predict(X.iloc[va]))})
            ridge=make_pipeline(ColumnTransformer([
                ("cat",OneHotEncoder(handle_unknown="ignore"),CATS),
                ("num",SimpleImputer(strategy="median",add_indicator=True),[c for c in X if c not in CATS])
            ]),Ridge(alpha=10))
            ridge.fit(X.iloc[tr],y[tr])
            results.append({"model":"Ridge","features":kind,**metrics(y[va],ridge.predict(X.iloc[va]))})
        cb=CatBoostRegressor(iterations=600,depth=7,learning_rate=.10,loss_function="RMSE",random_seed=42,thread_count=5,verbose=False,allow_writing_files=False)
        cb.fit(X.iloc[tr],y[tr],cat_features=CATS,eval_set=(X.iloc[va],y[va]),early_stopping_rounds=60)
        results.append({"model":"CatBoost","features":kind,**metrics(y[va],cb.predict(X.iloc[va]))})
        lg=lgb.LGBMRegressor(n_estimators=1200,learning_rate=.045,num_leaves=63,min_child_samples=35,reg_lambda=2,random_state=42,n_jobs=5,verbosity=-1)
        lg.fit(XL.iloc[tr],y[tr],eval_set=[(XL.iloc[va],y[va])],callbacks=[lgb.early_stopping(70,verbose=False)],categorical_feature=CATS)
        results.append({"model":"LightGBM","features":kind,**metrics(y[va],lg.predict(XL.iloc[va]))})
        candidates[kind]=lg
    table=pd.DataFrame(results)
    print(table.to_string(index=False))
    out=Path(args.output)
    out.mkdir(parents=True,exist_ok=True)
    table.to_csv(out/"validation_metrics.csv",index=False)
    # Export the LightGBM candidates only when they win validation within their feature set.
    for kind in candidates:
        best=table[table.features==kind].sort_values("RMSE").iloc[0]
        if best["model"]!="LightGBM":
            raise RuntimeError("Validation winner changed; review selection before evaluating test data")
    meta={"version":"smarthost-lgbm-v1","currency":"UNVERIFIED","target":"price",
          "source_sha256":digest,"seed":42,"split_counts":{k:len(v) for k,v in splits.items()},
          "selection_metric":"validation RMSE","categories":cats,"models":{}}
    for kind,model in candidates.items():
        X=frames[kind]
        filename=f"price_{kind}.txt"
        model.booster_.save_model(str(out/filename))
        meta["models"][kind]={"filename":filename,"features":list(X.columns),
                             "iterations":model.best_iteration_,"test_metrics":metrics(y[te],model.predict(X.iloc[te]))}
    (out/"model_metadata.json").write_text(json.dumps(meta,indent=2))
    print(json.dumps({k:v["test_metrics"] for k,v in meta["models"].items()},indent=2))

if __name__=="__main__":
    main()
