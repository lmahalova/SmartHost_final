# Built-in market sample

`market_sample.csv.gz` is a small sample of real listings from the Kaggle
[Airbnb Rental Price Prediction](https://www.kaggle.com/competitions/rental-price-predict/data) dataset
(`airbnb_train.csv`, license shown on Kaggle: MIT). It lets SmartHost show **similar listings** right after cloning,
without downloading the ~370 MB CSV or running an import.

- 6,340 listings: up to 60 per city (at most 30 of one room type), from all 108 dataset cities.
- Only listings from the **training** split of `scripts/split_dataset.py` (seed 42). No validation or test
  listing is included, so model evaluation is not affected.
- Columns match the `market_listings` table, without the free-text description; names are cut to 100 characters
  and amenities are normalized to the app's amenity list. Prices are the dataset's own (unverified) currency units.

The backend loads it automatically when the market table is empty (`app/market_sample.py`); a full import
(`python -m scripts.import_listings`) replaces it. Rebuild it after the dataset or split changes:

```bash
python -m scripts.build_market_sample
```
