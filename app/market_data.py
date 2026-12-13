"""Read historical Kaggle comparables from the training-only SQLite table."""
import sqlite3
from .database import connect_db, database_path
from .dataset_schema import CITIES, FEATURE_COLUMNS, normalize_amenities
from .errors import ApiError


class MarketDataUnavailable(ApiError):
    """No historical listings to compare with: the Kaggle import has not been run (or found none for the city).

    This is a setup state, not a server crash, so it is a 503 and does not count as a 5xx error
    for monitoring alerts. The price estimator catches it and falls back to the trained model alone.
    """

    def __init__(self, message: str):
        super().__init__('SERVICE_UNAVAILABLE', message)


def market_candidates(city):
    """Return complete comparable records in the requested market only.

    Missing room counts are retained in SQLite but excluded from this baseline.
    No synthetic or cross-city fallback is used.
    """
    canonical = next((c for c in CITIES if c.casefold() == city.strip().casefold()), None)
    if canonical is None:
        raise ApiError('VALIDATION_ERROR', 'No Kaggle market data for this location.',
                       details=[{'field': 'city', 'message': 'Choose a supported dataset location.'}])
    if not database_path().is_file():
        raise MarketDataUnavailable('Market database is not initialized. Run the dataset import.')
    try:
        with connect_db() as conn:
            rows = conn.execute('''SELECT id, name, city, property_type, room_type,
                accommodates, bedrooms, beds, bathrooms, amenities, host_is_superhost,
                number_of_reviews, review_scores_rating, latitude, longitude, price
                FROM market_listings WHERE city = ? AND bedrooms IS NOT NULL
                AND beds IS NOT NULL AND bathrooms IS NOT NULL ORDER BY id''', (canonical,)).fetchall()
            if not rows and not conn.execute('SELECT 1 FROM market_listings LIMIT 1').fetchone():
                raise MarketDataUnavailable('Market database is empty. Run the dataset import.')
    except sqlite3.Error as exc:
        raise ApiError('INTERNAL_ERROR', 'Market database is unavailable.') from exc
    if not rows:
        raise MarketDataUnavailable('No complete comparable listings for this location.')
    result = []
    for row in rows:
        listing = {field: row[column] for field, column in FEATURE_COLUMNS.items()}
        listing['amenities'] = normalize_amenities(listing['amenities'])
        status = listing['hostIsSuperhost']
        listing['hostIsSuperhost'] = None if status is None else bool(status)
        result.append(dict(listing, id=f"mkt_{row['id']}", title=row['name'], nightlyPrice=row['price']))
    return result
