"""SQLite storage for user-owned apartments (separate from market listings)."""
import copy
import json
import sqlite3
from uuid import uuid4
from .database import connect_db
from .dataset_schema import FEATURE_COLUMNS
from .errors import ApiError
from datetime import datetime, timezone
from typing import Optional


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _seed() -> list:
    # Listing features follow the Kaggle Airbnb dataset columns (see dataset_schema.py).
    def apt(id_, owner, title, city, ptype, rtype, accommodates, bedrooms, beds, baths, amenities,
            price, desc=None, superhost=False, reviews=0, rating=None):
        return {
            "id": id_, "ownerId": owner, "title": title, "city": city,
            "propertyType": ptype, "roomType": rtype, "accommodates": accommodates,
            "bedrooms": bedrooms, "beds": beds, "bathrooms": baths, "amenities": amenities,
            "hostIsSuperhost": superhost, "numberOfReviews": reviews, "reviewScoresRating": rating,
            "latitude": None, "longitude": None, "description": desc, "nightlyPrice": price,
            "createdAt": "2026-10-01T09:00:00Z", "updatedAt": "2026-10-01T09:00:00Z",
        }
    # Cities are Kaggle dataset locations, so "Estimate" and "View price" work for every demo apartment.
    return [
        # User A
        apt("apt_101", "user-a", "Sunny flat near Vondelpark", "Amsterdam", "Entire rental unit",
            "Entire home/apt", 4, 2, 2, 1.0, ["Wifi", "Kitchen", "Air conditioning"], 65.0,
            "Bright 2-bedroom flat in the city centre.", superhost=True, reviews=42, rating=4.8),
        apt("apt_102", "user-a", "Cosy studio by the Thames", "London", "Entire rental unit",
            "Entire home/apt", 2, 0, 1, 1.0, ["Wifi", "TV", "Waterfront"], 48.0, reviews=12, rating=4.6),
        apt("apt_103", "user-a", "Loft in the Gothic Quarter", "Barcelona", "Entire loft",
            "Entire home/apt", 6, 3, 3, 2.0, ["Wifi", "Free parking on premises", "Patio or balcony", "Kitchen"],
            90.0, "Quiet loft with a view over the old town."),
        # User B
        apt("apt_201", "user-b", "Family house in Lisbon", "Lisbon", "Entire home",
            "Entire home/apt", 8, 4, 5, 2.0, ["Wifi", "Free parking on premises", "Kitchen", "Washer"],
            110.0, "Spacious house close to the old town.", reviews=27, rating=4.7),
        apt("apt_202", "user-b", "Modern apartment in Berlin Mitte", "Berlin", "Entire rental unit",
            "Entire home/apt", 3, 1, 2, 1.0, ["Wifi", "Elevator", "Air conditioning"], 55.0),
        # Administrator
        apt("apt_301", "admin", "Demo listing owned by admin", "Paris", "Entire rental unit",
            "Entire home/apt", 2, 1, 1, 1.0, ["Wifi"], None,
            "Used to demonstrate that admins own resources too."),
    ]
    # NOTE: "apt_999" is intentionally NOT seeded -> use it to demonstrate 404.


# Demo apartments as first seeded in Azerbaijani cities, which are not in the Kaggle dataset.
# id -> (original title, original city, original description)
_LEGACY_DEMO = {
    "apt_101": ("Sunny flat near Fountain Square", "Baku", "Bright 2-bedroom flat in the city centre."),
    "apt_102": ("Cosy studio by the Boulevard", "Baku", None),
    "apt_103": ("Mountain loft in Gabala", "Gabala", "Quiet loft with mountain views."),
    "apt_201": ("Family house in Sheki", "Sheki", "Spacious house close to the old town."),
    "apt_202": ("Modern apartment in Ganja", "Ganja", None),
    "apt_301": ("Demo listing owned by admin", "Baku", "Used to demonstrate that admins own resources too."),
}


def relocate_legacy_demo_apartments(conn):
    """Move demo apartments seeded in non-dataset cities to their dataset-city versions.

    Databases created before the move still hold the Baku/Gabala/Sheki/Ganja demo apartments, whose
    estimates fail. Only apartments that still have their original title and city are updated, so
    anything a user edited is left alone. Safe to run on every start.
    """
    for item in _seed():
        old_title, old_city, _ = _LEGACY_DEMO[item["id"]]
        try:
            conn.execute("UPDATE apartments SET title = ?, city = ?, description = ? "
                         "WHERE id = ? AND title = ? AND city = ?",
                         (item["title"], item["city"], item["description"], item["id"], old_title, old_city))
        except sqlite3.IntegrityError:
            pass  # the owner already has an apartment with the new title: keep theirs untouched


COLUMNS = {"id": "id", "ownerId": "owner_id", "title": "title", **FEATURE_COLUMNS,
           "description": "description", "nightlyPrice": "nightly_price",
           "createdAt": "created_at", "updatedAt": "updated_at"}


def _values(item):
    return tuple(json.dumps(item[k], ensure_ascii=False) if k == "amenities" else item[k]
                 for k in COLUMNS)


def _item(row):
    if row is None:
        return None
    result = {k: row[v] for k, v in COLUMNS.items()}
    result["amenities"] = json.loads(result["amenities"])
    if result["hostIsSuperhost"] is not None:
        result["hostIsSuperhost"] = bool(result["hostIsSuperhost"])
    return result


_INSERT = f"INSERT INTO apartments ({', '.join(COLUMNS.values())}) VALUES ({', '.join('?' for _ in COLUMNS)})"


def seed_demo_apartments(conn):
    for item in _seed():
        conn.execute(_INSERT.replace("INSERT INTO", "INSERT OR IGNORE INTO", 1), _values(item))


def _write_error(exc):
    if "UNIQUE constraint failed: apartments.owner_id, apartments.title" in str(exc) or "idx_apartments_owner_title" in str(exc):
        raise ApiError("CONFLICT", "An apartment with this title already exists for this owner.") from exc
    raise exc


class ApartmentStore:
    def all(self) -> list:
        with connect_db() as conn:
            return [_item(row) for row in conn.execute("SELECT * FROM apartments ORDER BY rowid")]

    def get(self, apt_id: str) -> Optional[dict]:
        with connect_db() as conn:
            return _item(conn.execute("SELECT * FROM apartments WHERE id = ?", (apt_id,)).fetchone())

    def insert(self, owner_id: str, data: dict) -> dict:
        ts = now_iso()
        item = {"id": f"apt_{uuid4().hex}", "ownerId": owner_id, **data, "createdAt": ts, "updatedAt": ts}
        try:
            with connect_db() as conn:
                conn.execute(_INSERT, _values(item))
        except sqlite3.IntegrityError as exc:
            _write_error(exc)
        return item

    def replace(self, apt_id: str, data: dict) -> dict:
        with connect_db() as conn:
            conn.execute("BEGIN IMMEDIATE")
            old = _item(conn.execute("SELECT * FROM apartments WHERE id = ?", (apt_id,)).fetchone())
            if old is None:
                raise ApiError("NOT_FOUND", f"Apartment '{apt_id}' was not found.")
            item = {"id": apt_id, "ownerId": old["ownerId"], **data,
                    "createdAt": old["createdAt"], "updatedAt": now_iso()}
            try:
                conn.execute(f"UPDATE apartments SET {', '.join(c + ' = ?' for c in COLUMNS.values())} WHERE id = ?",
                             (*_values(item), apt_id))
            except sqlite3.IntegrityError as exc:
                _write_error(exc)
        return item

    def delete(self, apt_id: str) -> None:
        with connect_db() as conn:
            if conn.execute("DELETE FROM apartments WHERE id = ?", (apt_id,)).rowcount == 0:
                raise ApiError("NOT_FOUND", f"Apartment '{apt_id}' was not found.")


def public_view(item: dict) -> dict:
    """Copy of an item that is safe to return (no shared mutable references)."""
    return copy.deepcopy(item)
