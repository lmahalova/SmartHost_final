"""Import only the labeled training partition into the SQLite market table."""
import argparse
import csv
import json
import math
from pathlib import Path

from app.database import connect_db, database_path, initialize_database
from scripts.split_dataset import MANIFEST, TRAIN_CSV, SEED, fingerprint, partition

COLUMNS = ('id', 'name', 'description', 'city', 'property_type', 'room_type',
           'accommodates', 'bedrooms', 'beds', 'bathrooms', 'amenities',
           'host_is_superhost', 'number_of_reviews', 'review_scores_rating',
           'latitude', 'longitude', 'price')
INSERT = f"INSERT INTO market_listings ({', '.join(COLUMNS)}) VALUES ({', '.join('?' for _ in COLUMNS)})"


def numeric(value, integer=False, nullable=False):
    if value == '' and nullable:
        return None
    if integer:
        # CSV integer columns with missing values can be serialized as 2.0.
        from decimal import Decimal
        number = Decimal(value)
        if not number.is_finite() or number != number.to_integral_value():
            raise ValueError(f'Invalid integer: {value}')
        return int(number)
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f'Invalid number: {value}')
    return number


def listing_values(row):
    amenities = json.loads(row['amenities'])
    if not isinstance(amenities, list) or not all(isinstance(a, str) for a in amenities):
        raise ValueError('Amenities must be a JSON array of strings')
    superhost = {'t': 1, 'f': 0, '': None}[row['host_is_superhost']]
    for field in ('name', 'city', 'property_type', 'room_type'):
        if not row[field].strip():
            raise ValueError(f'Missing required field: {field}')
    return (int(row['id']), row['name'], row['description'] or None,
            row['city'], row['property_type'], row['room_type'],
            numeric(row['accommodates'], integer=True),
            numeric(row['bedrooms'], integer=True, nullable=True),
            numeric(row['beds'], integer=True, nullable=True),
            numeric(row['bathrooms'], nullable=True),
            json.dumps(amenities, ensure_ascii=False), superhost,
            numeric(row['number_of_reviews'], integer=True),
            numeric(row['review_scores_rating'], nullable=True),
            numeric(row['latitude']), numeric(row['longitude']), numeric(row['price']))


def import_listings(csv_path=TRAIN_CSV, manifest_path=MANIFEST, db_path=None):
    csv_path, manifest_path = Path(csv_path), Path(manifest_path)
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    if manifest['version'] != 1 or manifest['seed'] != SEED:
        raise ValueError('Unsupported split manifest')
    if fingerprint(csv_path) != manifest['source_sha256']:
        raise ValueError('CSV does not match the split manifest; regenerate the splits')
    splits = manifest['splits']
    all_ids = [i for name in ('train', 'validation', 'test') for i in splits[name]]
    if len(all_ids) != len(set(all_ids)) or partition(all_ids) != splits:
        raise ValueError('Invalid or overlapping split IDs')
    train_ids, expected_ids = set(splits['train']), set(all_ids)
    seen = set()
    initialize_database(db_path)
    csv.field_size_limit(10_000_000)
    with connect_db(db_path) as conn:
        # Replace only the market snapshot, atomically. Other tables remain untouched.
        conn.execute('DELETE FROM market_listings')
        batch = []
        with csv_path.open(encoding='utf-8-sig', newline='') as source:
            reader = csv.DictReader(source)
            if not set(COLUMNS) <= set(reader.fieldnames or []):
                raise ValueError('Missing required market columns')
            for row in reader:
                listing_id = int(row['id'])
                if listing_id in seen or listing_id not in expected_ids:
                    raise ValueError(f'Unexpected or duplicate listing ID: {listing_id}')
                seen.add(listing_id)
                if listing_id not in train_ids:
                    continue
                try:
                    batch.append(listing_values(row))
                except (ValueError, KeyError, ArithmeticError) as exc:
                    raise ValueError(f'Invalid listing {listing_id}: {exc}') from exc
                if len(batch) >= 1000:
                    conn.executemany(INSERT, batch)
                    batch.clear()
            conn.executemany(INSERT, batch)
        if seen != expected_ids or fingerprint(csv_path) != manifest['source_sha256']:
            raise ValueError('CSV and split manifest do not match')
        count = conn.execute('SELECT COUNT(*) FROM market_listings').fetchone()[0]
        if count != len(train_ids):
            raise ValueError('Unexpected imported row count')
        # The full import replaces the built-in sample (app/market_sample.py) that a fresh clone starts with.
        conn.execute("INSERT OR REPLACE INTO app_metadata VALUES ('market_source', 'full-import')")
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--csv', type=Path, default=TRAIN_CSV)
    parser.add_argument('--manifest', type=Path, default=MANIFEST)
    parser.add_argument('--db', type=Path, default=database_path())
    args = parser.parse_args()
    count = import_listings(args.csv, args.manifest, args.db)
    print(f'Imported {count:,} training listings into {args.db}')


if __name__ == '__main__':
    main()
