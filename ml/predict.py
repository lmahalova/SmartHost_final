"""Shared prediction interface for the exported SmartHost models."""
import json
from functools import lru_cache
from pathlib import Path
import lightgbm as lgb
import numpy as np
import pandas as pd
from .features import api_frame, apply_categories, augment

MODEL_DIR = Path(__file__).resolve().parents[1] / "models"

@lru_cache(maxsize=1)
def metadata():
    return json.loads((MODEL_DIR / "model_metadata.json").read_text())

@lru_cache(maxsize=2)
def load_model(kind):
    return lgb.Booster(model_file=str(MODEL_DIR / metadata()["models"][kind]["filename"]))

def model_frame(features, kind):
    if kind not in ("core", "extended"):
        raise ValueError("kind must be core or extended")
    meta = metadata()
    X = apply_categories(pd.concat([api_frame(f, kind == "extended") for f in features], ignore_index=True), meta["categories"])
    if X["city"].isna().any():
        raise ValueError("City is outside the trained model's supported locations")
    if meta["models"][kind].get("augmented", False):
        X = augment(X)
    return X[meta["models"][kind]["features"]]

def predict_price(features, kind="core"):
    X = model_frame([features], kind)
    value = float(load_model(kind).predict(X, num_threads=1)[0])
    return {"estimatedPrice": max(0.0, value), "currency": metadata()["currency"],
            "modelVersion": metadata()["version"] + "-" + kind}

def explain_price(features, kind, missing_amenities):
    """Return raw prediction, TreeSHAP contributions and amenity what-if deltas."""
    variants = [features] + [dict(features, amenities=[*features.get("amenities", []), a]) for a in missing_amenities]
    X = model_frame(variants, kind)
    model = load_model(kind)
    values = model.predict(X, num_threads=1)
    contributions = model.predict(X.iloc[:1], pred_contrib=True, num_threads=1)[0]
    return float(values[0]), dict(zip(X.columns, map(float, contributions[:-1]))), float(contributions[-1]), dict(zip(missing_amenities, map(float, values[1:] - values[0])))
