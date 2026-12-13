"""Build the small market sample that ships with the repo (data/sample/market_sample.csv.gz).

The full Kaggle CSV (~370 MB) is not in Git, so a fresh clone has no historical listings for the
"Similar listings" box. This script picks a small, deterministic sample of complete listings from the
TRAINING split only (the same split as scripts/split_dataset.py, so no validation/test listing is ever
shown in the app) and writes it compressed. The backend loads it automatically when the market table
is empty (app/market_sample.py). Run it only when the dataset or the split changes:

    python -m scripts.build_market_sample
"""
import argparse
import csv
import gzip
import hashlib
import json
from collections import defaultdict
from pathlib import Path

from app.dataset_schema import normalize_amenities
from scripts.import_listings import listing_values
from scripts.split_dataset import SEED, TRAIN_CSV, fingerprint, partition, read_ids

ROOT = Path(__file__).resolve().parents[1]
SAMPLE_CSV = ROOT / 'data/sample/market_sample.csv.gz'
PER_CITY = 60        # listings kept per city
PER_ROOM_TYPE = 30   # at most this many of one room type per city, so private/shared/hotel rooms are covered
MAX_NAME = 100

# Same columns as market_listings, without the long free-text description.
COLUMNS = ('id', 'name', 'city', 'property_type', 'room_type', 'accommodates', 'bedrooms', 'beds',
           'bathrooms', 'amenities', 'host_is_superhost', 'number_of_reviews', 'review_scores_rating',
           'latitude', 'longitude', 'price')


def _order(listing_id: int) -> bytes:
    """Stable, seed-based order, independent of the row order in the CSV."""
    return hashlib.sha256(f'sample:{SEED}:{listing_id}'.encode()).digest()


def build_sample(csv_path=TRAIN_CSV, output=SAMPLE_CSV, per_city=PER_CITY, per_room_type=PER_ROOM_TYPE):
    csv_path, output = Path(csv_path), Path(output)
    digest = fingerprint(csv_path)
    train_ids = set(partition(read_ids(csv_path))['train'])

    # Collect complete training listings (the comparables query skips rows with missing room counts).
    by_city = defaultdict(list)
    csv.field_size_limit(10_000_000)
    with csv_path.open(encoding='utf-8-sig', newline='') as source:
        for row in csv.DictReader(source):
            listing_id = int(row['id'])
            if listing_id not in train_ids:
                continue
            try:
                values = listing_values(row)
            except (ValueError, KeyError, ArithmeticError):
                continue
            record = dict(zip(('id', 'name', 'description', 'city', 'property_type', 'room_type',
                               'accommodates', 'bedrooms', 'beds', 'bathrooms', 'amenities',
                               'host_is_superhost', 'number_of_reviews', 'review_scores_rating',
                               'latitude', 'longitude', 'price'), values))
            if None in (record['bedrooms'], record['beds'], record['bathrooms']):
                continue
            by_city[record['city']].append(record)

    chosen = []
    for city in sorted(by_city):
        per_room = defaultdict(int)
        kept = 0
        for record in sorted(by_city[city], key=lambda r: _order(r['id'])):
            if kept >= per_city:
                break
            if per_room[record['room_type']] >= per_room_type:
                continue
            per_room[record['room_type']] += 1
            kept += 1
            chosen.append(record)

    if fingerprint(csv_path) != digest:
        raise ValueError('Source CSV changed while building the sample')

    output.parent.mkdir(parents=True, exist_ok=True)
    # mtime=0 makes the .gz byte-identical on every run, so rebuilding does not create Git noise.
    with gzip.GzipFile(output, 'wb', mtime=0) as raw, \
            open_text(raw) as target:
        writer = csv.writer(target, lineterminator='\n')
        writer.writerow(COLUMNS)
        for r in sorted(chosen, key=lambda r: (r['city'], r['id'])):
            writer.writerow([
                r['id'], r['name'].strip()[:MAX_NAME], r['city'], r['property_type'], r['room_type'],
                r['accommodates'], r['bedrooms'], r['beds'], r['bathrooms'],
                json.dumps(normalize_amenities(r['amenities']), ensure_ascii=False),
                '' if r['host_is_superhost'] is None else r['host_is_superhost'],
                r['number_of_reviews'],
                '' if r['review_scores_rating'] is None else r['review_scores_rating'],
                r['latitude'], r['longitude'], r['price'],
            ])
    return {'listings': len(chosen), 'cities': len(by_city), 'source_sha256': digest, 'path': str(output)}


def open_text(binary):
    import io
    return io.TextIOWrapper(binary, encoding='utf-8', newline='')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--csv', type=Path, default=TRAIN_CSV)
    parser.add_argument('--output', type=Path, default=SAMPLE_CSV)
    args = parser.parse_args()
    info = build_sample(args.csv, args.output)
    print(f"Wrote {info['listings']:,} training listings from {info['cities']} cities to {info['path']}")


if __name__ == '__main__':
    main()
