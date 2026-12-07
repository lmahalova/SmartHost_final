"""Shared training/inference transformations for SmartHost."""
import numpy as np
import pandas as pd
from app.dataset_schema import AMENITIES, normalize_amenities, to_dataset_row

CATS = ["city", "property_type", "room_type"]
NUMS = ["accommodates", "bedrooms", "beds", "bathrooms"]
OPTIONAL = ["host_is_superhost", "number_of_reviews", "review_scores_rating"]
RAW_COLUMNS = CATS + NUMS + ["amenities"] + OPTIONAL

def prepare(frame, extended=False):
    d = frame.copy()
    for c in RAW_COLUMNS:
        if c not in d:
            d[c] = None
    X = d[CATS].fillna("__missing__").astype(str).copy()
    for c in NUMS:
        X[c] = pd.to_numeric(d[c], errors="coerce")
    flags = np.zeros((len(d), len(AMENITIES)), dtype=np.uint8)
    lookup = {v:i for i,v in enumerate(AMENITIES)}
    for i, v in enumerate(d.amenities):
        if v is None or (isinstance(v, float) and np.isnan(v)):
            v = []
        for a in normalize_amenities(v):
            flags[i, lookup[a]] = 1
    for i, a in enumerate(AMENITIES):
        X["amenity_" + a] = flags[:, i]
    X["amenity_count"] = flags.sum(axis=1)
    if extended:
        X["host_is_superhost"] = d.host_is_superhost.map({"t":1, "f":0, True:1, False:0})
        for c in OPTIONAL[1:]:
            X[c] = pd.to_numeric(d[c], errors="coerce")
    return X

def apply_categories(X, categories):
    X = X.copy()
    for c in CATS:
        X[c] = pd.Categorical(X[c], categories=categories[c])
    return X

def api_frame(features, extended=False):
    return prepare(pd.DataFrame([to_dataset_row(features)]), extended)

def augment(X):
    X=X.copy()
    for name,a,b in [('guests_per_bedroom','accommodates','bedrooms'),('guests_per_bed','accommodates','beds'),('guests_per_bath','accommodates','bathrooms'),('beds_per_bedroom','beds','bedrooms')]:
        X[name]=X[a]/X[b].clip(lower=1)
    return X
