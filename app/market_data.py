"""Reference market listings used by the baseline price estimator.

These records are a small, hand-curated stand-in for the Kaggle rental dataset
described in the project proposal. They are read-only and are NOT apartments of
any SmartHost user: they only serve as "comparable listings" (FR-04) and as the
market reference for the price estimate (FR-03) until the trained ML model is
plugged in.
"""


def _l(id_, title, city, ptype, guests, beds, baths, amenities, price):
    return {
        "id": id_, "title": title, "city": city, "propertyType": ptype,
        "guests": guests, "bedrooms": beds, "bathrooms": baths,
        "amenities": amenities, "nightlyPrice": price,
    }


MARKET_LISTINGS = [
    _l('mkt_001', 'Studio near metro in Baku', 'Baku', 'studio', 1, 0, 1, ['wifi', 'kitchen', 'parking', 'tv', 'elevator'], 47.0),
    _l('mkt_002', 'Design loft in Baku', 'Baku', 'loft', 3, 1, 1, ['wifi', 'kitchen', 'tv', 'elevator', 'sea_view'], 84.0),
    _l('mkt_003', 'Industrial loft in Baku', 'Baku', 'loft', 5, 2, 2, ['wifi', 'balcony'], 79.0),
    _l('mkt_004', 'Family house in Baku', 'Baku', 'house', 9, 4, 2, ['wifi', 'parking', 'air_conditioning', 'washer', 'sea_view'], 171.0),
    _l('mkt_005', 'Family house in Baku', 'Baku', 'house', 3, 2, 1, ['wifi', 'air_conditioning', 'balcony', 'washer'], 78.0),
    _l('mkt_006', 'Guest house in Baku', 'Baku', 'house', 6, 3, 3, ['wifi', 'kitchen', 'parking', 'air_conditioning', 'sea_view'], 135.0),
    _l('mkt_007', 'Studio near metro in Baku', 'Baku', 'studio', 1, 0, 1, ['wifi', 'balcony', 'washer', 'tv'], 48.0),
    _l('mkt_008', 'Central apartment in Baku', 'Baku', 'apartment', 3, 2, 2, ['wifi', 'air_conditioning', 'balcony', 'washer', 'tv', 'sea_view'], 98.0),
    _l('mkt_009', 'Guest house in Baku', 'Baku', 'house', 6, 3, 3, ['wifi', 'kitchen', 'balcony', 'washer'], 142.0),
    _l('mkt_010', 'Minimal studio in Baku', 'Baku', 'studio', 2, 0, 1, ['wifi', 'parking', 'air_conditioning', 'washer', 'elevator'], 56.0),
    _l('mkt_011', 'Guest house in Baku', 'Baku', 'house', 8, 4, 2, ['wifi', 'balcony', 'washer', 'tv'], 118.0),
    _l('mkt_012', 'Design loft in Baku', 'Baku', 'loft', 4, 2, 1, ['parking', 'air_conditioning', 'balcony', 'washer'], 80.0),
    _l('mkt_013', 'Cosy studio in Gabala', 'Gabala', 'studio', 1, 0, 1, ['wifi'], 34.0),
    _l('mkt_014', 'Garden house in Gabala', 'Gabala', 'house', 4, 2, 2, ['wifi', 'kitchen', 'balcony', 'washer'], 98.0),
    _l('mkt_015', 'Cosy studio in Gabala', 'Gabala', 'studio', 1, 0, 1, ['wifi', 'kitchen', 'washer', 'tv', 'elevator'], 38.0),
    _l('mkt_016', 'Bright apartment in Gabala', 'Gabala', 'apartment', 7, 3, 3, ['wifi', 'parking', 'balcony', 'elevator'], 102.0),
    _l('mkt_017', 'Minimal studio in Gabala', 'Gabala', 'studio', 2, 0, 1, ['wifi', 'balcony', 'washer', 'elevator'], 40.0),
    _l('mkt_018', 'Design loft in Sheki', 'Sheki', 'loft', 5, 3, 3, ['wifi', 'parking', 'air_conditioning', 'balcony', 'washer', 'tv'], 127.0),
    _l('mkt_019', 'Design loft in Sheki', 'Sheki', 'loft', 4, 2, 2, ['wifi', 'parking', 'washer', 'elevator'], 83.0),
    _l('mkt_020', 'Guest house in Sheki', 'Sheki', 'house', 8, 4, 3, ['wifi', 'kitchen', 'parking', 'balcony'], 146.0),
    _l('mkt_021', 'Minimal studio in Sheki', 'Sheki', 'studio', 2, 0, 1, ['wifi', 'parking', 'air_conditioning', 'tv', 'elevator'], 32.0),
    _l('mkt_022', 'Compact studio in Ganja', 'Ganja', 'studio', 2, 0, 1, ['wifi', 'washer'], 23.0),
    _l('mkt_023', 'Bright apartment in Ganja', 'Ganja', 'apartment', 7, 3, 2, ['wifi', 'kitchen', 'tv', 'elevator'], 83.0),
    _l('mkt_024', 'Bright apartment in Ganja', 'Ganja', 'apartment', 3, 1, 1, ['wifi', 'air_conditioning', 'balcony', 'tv', 'elevator'], 58.0),
    _l('mkt_025', 'Industrial loft in Ganja', 'Ganja', 'loft', 2, 1, 1, ['air_conditioning', 'balcony', 'washer', 'elevator'], 56.0),
    _l('mkt_026', 'City view flat in Ganja', 'Ganja', 'apartment', 4, 2, 2, ['wifi', 'washer', 'tv', 'elevator'], 76.0),
    _l('mkt_027', 'Design loft in Quba', 'Quba', 'loft', 4, 2, 2, ['wifi', 'parking', 'air_conditioning', 'elevator'], 95.0),
    _l('mkt_028', 'Attic loft in Quba', 'Quba', 'loft', 7, 3, 2, ['wifi', 'kitchen', 'parking', 'balcony', 'tv', 'elevator'], 102.0),
    _l('mkt_029', 'Guest house in Quba', 'Quba', 'house', 7, 4, 3, ['wifi', 'air_conditioning'], 107.0),
    _l('mkt_030', 'Bright apartment in Quba', 'Quba', 'apartment', 3, 1, 1, ['wifi', 'parking', 'balcony', 'washer'], 65.0),
    _l('mkt_031', 'Seaside studio in Lankaran', 'Lankaran', 'studio', 1, 0, 1, ['air_conditioning', 'tv', 'elevator', 'sea_view'], 48.0),
    _l('mkt_032', 'Attic loft in Lankaran', 'Lankaran', 'loft', 1, 1, 1, ['wifi', 'kitchen', 'elevator'], 50.0),
    _l('mkt_033', 'Pool studio in Lankaran', 'Lankaran', 'studio', 2, 0, 1, ['wifi', 'kitchen', 'air_conditioning', 'tv', 'pool'], 49.0),
    _l('mkt_034', 'Compact studio in Shamakhi', 'Shamakhi', 'studio', 1, 0, 1, ['wifi', 'air_conditioning', 'balcony', 'washer', 'tv'], 33.0),
    _l('mkt_035', 'Cosy studio in Shamakhi', 'Shamakhi', 'studio', 3, 0, 1, ['wifi', 'kitchen', 'parking', 'air_conditioning', 'balcony', 'tv'], 51.0),
    _l('mkt_036', 'Renovated flat in Shamakhi', 'Shamakhi', 'apartment', 5, 3, 1, ['wifi', 'air_conditioning', 'tv', 'elevator'], 85.0),
]
