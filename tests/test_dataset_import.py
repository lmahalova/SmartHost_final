import csv
import json
import sqlite3

import pytest

from app.database import connect_db, initialize_database
from scripts.import_listings import COLUMNS, import_listings
from scripts.split_dataset import create_manifest, partition


@pytest.fixture
def source(tmp_path):
    path = tmp_path / 'train.csv'
    with path.open('w', newline='', encoding='utf-8') as file:
        writer = csv.DictWriter(file, fieldnames=COLUMNS)
        writer.writeheader()
        for i in range(1, 21):
            writer.writerow(dict(id=i, name=f'Listing {i}', description='', city='London',
                property_type='Entire rental unit', room_type='Entire home/apt',
                accommodates=2, bedrooms='', beds='2.0', bathrooms=1.5,
                amenities='["Wifi", "Private pool", "Pool view"]', host_is_superhost='',
                number_of_reviews=0, review_scores_rating='', latitude=51.5,
                longitude=-0.1, price=100))
    return path


def test_split_is_reproducible_and_disjoint(source, tmp_path):
    first = create_manifest(source, tmp_path / 'first.json')
    second = create_manifest(source, tmp_path / 'second.json')
    assert first == second
    splits = first['splits']
    assert [len(splits[k]) for k in ('train', 'validation', 'test')] == [16, 2, 2]
    assert partition(list(range(20, 0, -1))) == splits
    assert len(set(sum(splits.values(), []))) == 20


def test_import_only_training_and_preserve_raw_values(source, tmp_path):
    manifest = tmp_path / 'splits.json'
    splits = create_manifest(source, manifest)['splits']
    db = tmp_path / 'test.db'
    assert import_listings(source, manifest, db) == 16
    with connect_db(db) as conn:
        rows = conn.execute('SELECT * FROM market_listings').fetchall()
        assert {r['id'] for r in rows} == set(splits['train'])
        assert all(r['bedrooms'] is None and r['host_is_superhost'] is None and
                   r['review_scores_rating'] is None and r['description'] is None for r in rows)
        assert all(r['beds'] == 2 and r['bathrooms'] == 1.5 and r['price'] == 100 for r in rows)
        assert json.loads(rows[0]['amenities']) == ['Wifi', 'Private pool', 'Pool view']


def test_reimport_preserves_users(source, tmp_path):
    manifest, db = tmp_path / 'splits.json', tmp_path / 'test.db'
    create_manifest(source, manifest)
    initialize_database(db)
    with connect_db(db) as conn:
        conn.execute("INSERT INTO users VALUES ('u', 'User', 'u@example.test', 'hash', 'host')")
    assert import_listings(source, manifest, db) == 16
    assert import_listings(source, manifest, db) == 16
    with connect_db(db) as conn:
        assert conn.execute('SELECT COUNT(*) FROM users').fetchone()[0] == 1
        assert conn.execute('SELECT COUNT(*) FROM market_listings').fetchone()[0] == 16


def test_changed_source_rejected(source, tmp_path):
    manifest, db = tmp_path / 'splits.json', tmp_path / 'test.db'
    create_manifest(source, manifest)
    with source.open('a') as file:
        file.write('\n')
    with pytest.raises(ValueError, match='does not match'):
        import_listings(source, manifest, db)
    assert not db.exists()


def test_failed_import_rolls_back_existing_market(source, tmp_path):
    manifest, db = tmp_path / 'splits.json', tmp_path / 'test.db'
    splits = create_manifest(source, manifest)['splits']
    import_listings(source, manifest, db)
    with source.open(newline='') as file:
        rows = list(csv.DictReader(file))
    for row in rows:
        if int(row['id']) == splits['train'][0]:
            row['price'] = '-1'
    with source.open('w', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    create_manifest(source, manifest)
    with pytest.raises(sqlite3.IntegrityError):
        import_listings(source, manifest, db)
    with connect_db(db) as conn:
        assert conn.execute('SELECT COUNT(*) FROM market_listings').fetchone()[0] == 16
        assert conn.execute('SELECT MIN(price) FROM market_listings').fetchone()[0] == 100
