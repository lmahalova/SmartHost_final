"""SQLite connection and schema initialization for SmartHost.

Run scripts.init_db explicitly before importing market listings. The API
initializes missing tables and demo data on startup.
"""
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from . import monitoring

DEFAULT_DB_PATH = Path(__file__).resolve().parents[1] / "data" / "smarthost.db"
SCHEMA_PATH = Path(__file__).with_name("schema.sql")


def database_path():
    return Path(os.environ.get("SMARTHOST_DB_PATH", DEFAULT_DB_PATH)).expanduser()


@contextmanager
def connect_db(path=None):
    """Open a connection, commit on success, roll back on error, and close.

    Any SQLite error, while connecting or in a query run inside the `with` block, is also reported to
    monitoring (Telegram alert "Cannot connect to the database") and then raised as before.
    """
    path = Path(path) if path is not None else database_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        conn = sqlite3.connect(path, timeout=10)
    except sqlite3.Error as exc:
        monitoring.record_db_error(exc)
        raise
    try:
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        with conn:
            yield conn
    except sqlite3.Error as exc:
        monitoring.record_db_error(exc)
        raise
    finally:
        conn.close()


def ping(path=None) -> bool:
    """True if the database answers a trivial query (used by GET /api/v1/health)."""
    try:
        with connect_db(path) as conn:
            conn.execute("SELECT 1").fetchone()
        return True
    except Exception:
        return False


def initialize_database(path=None):
    """Create missing tables and indexes without deleting existing records."""
    with connect_db(path) as conn:
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))


def initialize_application():
    """Initialize application tables and seed demo data once.

    Market data is only added when the market table is empty: then the small built-in sample of
    Kaggle training listings is loaded (app/market_sample.py), so similar listings work without an
    import. Imported market data is never touched.
    """
    from .accounts import seed_demo_accounts
    from .market_sample import load_sample_if_empty
    from .store import relocate_legacy_demo_apartments, seed_demo_apartments
    initialize_database()
    with connect_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        if conn.execute("SELECT 1 FROM app_metadata WHERE key = 'demo_seeded'").fetchone() is None:
            seed_demo_accounts(conn)
            seed_demo_apartments(conn)
            conn.execute("INSERT INTO app_metadata VALUES ('demo_seeded', '1')")
        # Older databases were seeded with demo apartments in cities outside the dataset.
        relocate_legacy_demo_apartments(conn)
        load_sample_if_empty(conn)
