"""Generate the small category catalogue from the labeled Kaggle CSV."""
import json
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def generate(source, destination):
    data = pd.read_csv(source, usecols=['city', 'property_type', 'room_type'])
    catalogue = {
        'cities': sorted(data['city'].dropna().unique()),
        'propertyTypes': sorted(data['property_type'].dropna().unique()),
        'propertyTypesByRoom': {
            room: sorted(group['property_type'].dropna().unique())
            for room, group in data.groupby('room_type')
        },
    }
    destination.write_text(json.dumps(catalogue, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


if __name__ == '__main__':
    generate(ROOT / 'data/raw/airbnb_train.csv', ROOT / 'app/dataset_categories.json')
