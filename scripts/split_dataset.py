"""Create reproducible listing-level splits of the labeled Kaggle CSV."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TRAIN_CSV = ROOT / 'data/raw/airbnb_train.csv'
MANIFEST = ROOT / 'data/raw/split_ids.json'
SEED = 42


def fingerprint(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as source:
        for block in iter(lambda: source.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def read_ids(path):
    csv.field_size_limit(10_000_000)
    with Path(path).open(encoding='utf-8-sig', newline='') as source:
        reader = csv.DictReader(source)
        if not {'id', 'price'} <= set(reader.fieldnames or []):
            raise ValueError('Expected labeled training CSV with id and price')
        ids = [int(row['id']) for row in reader]
    if len(ids) != len(set(ids)) or len(ids) < 10:
        raise ValueError('Expected at least ten unique listing IDs')
    return ids


def partition(ids, seed=SEED):
    # Hash-based ordering is stable across Python versions and input row order.
    ordered = sorted(ids, key=lambda i: (hashlib.sha256(f'{seed}:{i}'.encode()).digest(), i))
    n = len(ordered)
    a, b = n * 8 // 10, n * 9 // 10
    return {'train': ordered[:a], 'validation': ordered[a:b], 'test': ordered[b:]}


def create_manifest(csv_path=TRAIN_CSV, output=MANIFEST):
    csv_path, output = Path(csv_path), Path(output)
    digest = fingerprint(csv_path)
    splits = partition(read_ids(csv_path))
    if fingerprint(csv_path) != digest:
        raise ValueError('Source CSV changed while splitting')
    manifest = {'version': 1, 'seed': SEED, 'source_sha256': digest, 'splits': splits}
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix(output.suffix + '.tmp')
    temporary.write_text(json.dumps(manifest), encoding='utf-8')
    temporary.replace(output)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--csv', type=Path, default=TRAIN_CSV)
    parser.add_argument('--output', type=Path, default=MANIFEST)
    args = parser.parse_args()
    manifest = create_manifest(args.csv, args.output)
    for name, ids in manifest['splits'].items():
        print(f'{name}: {len(ids):,}')
    print(f'Split manifest: {args.output}')


if __name__ == '__main__':
    main()
