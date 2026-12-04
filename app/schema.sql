BEGIN;

CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY NOT NULL,
    name TEXT NOT NULL,
    email TEXT NOT NULL COLLATE NOCASE UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('host', 'user', 'admin'))
);

CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY NOT NULL,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS app_metadata (
    key TEXT PRIMARY KEY NOT NULL,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS apartments (
    id TEXT PRIMARY KEY NOT NULL,
    owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    description TEXT,
    city TEXT NOT NULL,
    property_type TEXT NOT NULL,
    room_type TEXT NOT NULL,
    accommodates INTEGER NOT NULL CHECK (accommodates BETWEEN 1 AND 16),
    bedrooms INTEGER NOT NULL CHECK (bedrooms >= 0),
    beds INTEGER NOT NULL CHECK (beds >= 0),
    bathrooms REAL NOT NULL CHECK (bathrooms >= 0),
    amenities TEXT NOT NULL DEFAULT '[]',
    host_is_superhost INTEGER CHECK (host_is_superhost IN (0, 1)),
    number_of_reviews INTEGER NOT NULL DEFAULT 0 CHECK (number_of_reviews >= 0),
    review_scores_rating REAL CHECK (review_scores_rating BETWEEN 0 AND 5),
    latitude REAL CHECK (latitude BETWEEN -90 AND 90),
    longitude REAL CHECK (longitude BETWEEN -180 AND 180),
    nightly_price REAL CHECK (nightly_price > 0),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    CHECK ((latitude IS NULL) = (longitude IS NULL))
);

-- Historical labeled listings are independent of user-owned apartments.
-- Nullable source features retain missing values for later preprocessing.
CREATE TABLE IF NOT EXISTS market_listings (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT,
    city TEXT NOT NULL,
    property_type TEXT NOT NULL,
    room_type TEXT NOT NULL,
    accommodates INTEGER NOT NULL CHECK (accommodates >= 1),
    bedrooms INTEGER CHECK (bedrooms >= 0),
    beds INTEGER CHECK (beds >= 0),
    bathrooms REAL CHECK (bathrooms >= 0),
    amenities TEXT NOT NULL,
    host_is_superhost INTEGER CHECK (host_is_superhost IN (0, 1)),
    number_of_reviews INTEGER NOT NULL CHECK (number_of_reviews >= 0),
    review_scores_rating REAL CHECK (review_scores_rating BETWEEN 0 AND 5),
    latitude REAL NOT NULL CHECK (latitude BETWEEN -90 AND 90),
    longitude REAL NOT NULL CHECK (longitude BETWEEN -180 AND 180),
    price REAL NOT NULL CHECK (price > 0)
);

-- Keep an input snapshot so saved results remain meaningful after edits.
CREATE TABLE IF NOT EXISTS price_estimates (
    id INTEGER PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    apartment_id TEXT REFERENCES apartments(id) ON DELETE SET NULL,
    input_json TEXT NOT NULL,
    estimated_price REAL NOT NULL CHECK (estimated_price >= 0),
    lower_bound REAL NOT NULL CHECK (lower_bound >= 0),
    upper_bound REAL NOT NULL,
    currency TEXT NOT NULL,
    model_version TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (lower_bound <= estimated_price AND estimated_price <= upper_bound)
);

CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id);
CREATE INDEX IF NOT EXISTS idx_sessions_expiry ON sessions(expires_at);
CREATE UNIQUE INDEX IF NOT EXISTS idx_apartments_owner_title
ON apartments(owner_id, title COLLATE NOCASE);
CREATE INDEX IF NOT EXISTS idx_apartments_owner ON apartments(owner_id);
CREATE INDEX IF NOT EXISTS idx_apartments_city ON apartments(city);
CREATE INDEX IF NOT EXISTS idx_market_location_type ON market_listings(city, room_type, property_type);
CREATE INDEX IF NOT EXISTS idx_estimates_user ON price_estimates(user_id);
CREATE INDEX IF NOT EXISTS idx_estimates_apartment ON price_estimates(apartment_id);

COMMIT;
