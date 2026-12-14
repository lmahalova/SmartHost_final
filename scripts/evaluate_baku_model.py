"""Check the synthetic Baku model (models/price_baku_synthetic.txt) against real Baku Airbnb prices.

    python -m scripts.evaluate_baku_model [path/to/airroi_baku_listings.csv]

The Baku model is trained on simulated prices (ml/train_baku_synthetic.py), because there is no Baku listing
data to train on. This script measures how far its prices are from real nightly prices.

Test data: the free AirROI Baku sample (https://www.airroi.com, licence CC BY-NC 4.0, 100 listings). It is
not committed: download it to data/raw/airroi_baku_listings.csv (data/raw/ is git-ignored). The real price
is `ttm_avg_rate_native`, the average nightly rate over the last 12 months in AZN. Only entire homes with
guests, bedrooms, beds and baths filled in are used (the Baku model supports entire apartments only).

Compared with a simple baseline: always answering the median real Baku price. Results are printed and
written to docs/evaluation/baku_model_check.json.
"""
import json
import sys
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.dataset_schema import AMENITIES  # noqa: E402

DEFAULT_CSV = ROOT / "data" / "raw" / "airroi_baku_listings.csv"
MODEL = ROOT / "models" / "price_baku_synthetic.txt"
OUT = ROOT / "docs" / "evaluation" / "baku_model_check.json"


def amenity_flags(text) -> list:
    names = {a.casefold(): a for a in AMENITIES}
    present = {names.get(part.strip().casefold()) for part in str(text).split(",")}
    return [int(a in present) for a in AMENITIES]


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    path = Path(argv[0]) if argv else DEFAULT_CSV
    if not path.is_file():
        print(f"{path} not found. Download the AirROI Baku sample there (see the docstring).")
        return 1
    data = pd.read_csv(path, escapechar="\\").dropna(subset=["guests", "bedrooms", "beds", "baths"])
    data = data[data.room_type == "entire_home"]
    X = np.array([[r.bedrooms, r.beds, r.baths, r.guests] + amenity_flags(r.amenities)
                  for r in data.itertuples()], dtype=float)
    predicted = lgb.Booster(model_file=str(MODEL)).predict(X, num_threads=1)
    real = data.ttm_avg_rate_native.to_numpy(dtype=float)
    error = np.abs(predicted - real)
    baseline = np.abs(np.median(real) - real)
    summary = {
        "listings": int(len(real)),
        "mae_azn": round(float(error.mean()), 1),
        "baseline_median_mae_azn": round(float(baseline.mean()), 1),
        "within_25_percent": int((error / real <= 0.25).sum()),
        "median_percent_error": round(float(100 * np.median(error / real)), 1),
        "under_predicted": int((predicted < real).sum()),
        "median_predicted_azn": round(float(np.median(predicted))),
        "median_real_azn": round(float(np.median(real))),
        "by_bedrooms": {int(b): {"listings": int((data.bedrooms == b).sum()),
                                 "median_predicted": round(float(np.median(predicted[data.bedrooms.values == b]))),
                                 "median_real": round(float(np.median(real[data.bedrooms.values == b])))}
                        for b in sorted(data.bedrooms.unique())},
        "data": "AirROI Baku sample (CC BY-NC 4.0), ttm_avg_rate_native, entire homes only",
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print(f"Written to {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
