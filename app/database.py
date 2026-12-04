"""SQLite connection and schema initialization for SmartHost.

Run scripts.init_db explicitly before importing market listings. The API
initializes missing tables and demo data on startup.
"""
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

DEFAULT_DB_PATH = Path(__file__).resolve().parents[1] / "data" / "smarthost.db"
SCHEMA_PATH = Path(__file__).with_name("schema.sql")


def database_path():
    return Path(os.environ.get("SMARTHOST_DB_PATH", DEFAULT_DB_PATH)).expanduser()


@contextmanager
def connect_db(path=None):
    """Open a connection, commit on success, roll back on error, and close."""
    path = Path(path) if path is not None else database_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=10)
    try:
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        with conn:
            yield conn
    finally:
        conn.close()


def initialize_database(path=None):
    """Create missing tables and indexes without deleting existing records."""
    with connect_db(path) as conn:
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))


def initialize_application():
    """Initialize application tables and seed demo data once, without touching market data."""
    from .accounts import seed_demo_accounts
    from .store import seed_demo_apartments
    initialize_database()
    with connect_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        if conn.execute("SELECT 1 FROM app_metadata WHERE key = 'demo_seeded'").fetchone() is None:
            seed_demo_accounts(conn)
            seed_demo_apartments(conn)
            conn.execute("INSERT INTO app_metadata VALUES ('demo_seeded', '1')")
