"""In-memory mock database. Resets every time the server restarts."""
import copy
from datetime import datetime, timezone
from typing import Optional


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _seed() -> list:
    def apt(id_, owner, title, city, ptype, guests, beds, baths, amenities, price, desc=None):
        return {
            "id": id_, "ownerId": owner, "title": title, "city": city,
            "propertyType": ptype, "guests": guests, "bedrooms": beds, "bathrooms": baths,
            "amenities": amenities, "description": desc, "nightlyPrice": price,
            "createdAt": "2026-10-01T09:00:00Z", "updatedAt": "2026-10-01T09:00:00Z",
        }
    return [
        # User A
        apt("apt_101", "user-a", "Sunny flat near Fountain Square", "Baku", "apartment", 4, 2, 1,
            ["wifi", "kitchen", "air_conditioning"], 65.0, "Bright 2-bedroom flat in the city centre."),
        apt("apt_102", "user-a", "Cosy studio by the Boulevard", "Baku", "studio", 2, 0, 1,
            ["wifi", "tv", "sea_view"], 48.0),
        apt("apt_103", "user-a", "Mountain loft in Gabala", "Gabala", "loft", 6, 3, 2,
            ["wifi", "parking", "balcony", "kitchen"], 90.0, "Quiet loft with mountain views."),
        # User B
        apt("apt_201", "user-b", "Family house in Sheki", "Sheki", "house", 8, 4, 2,
            ["wifi", "parking", "kitchen", "washer"], 110.0, "Spacious house close to the old town."),
        apt("apt_202", "user-b", "Modern apartment in Ganja", "Ganja", "apartment", 3, 1, 1,
            ["wifi", "elevator", "air_conditioning"], 55.0),
        # Administrator
        apt("apt_301", "admin", "Demo listing owned by admin", "Baku", "apartment", 2, 1, 1,
            ["wifi"], None, "Used to demonstrate that admins own resources too."),
    ]
    # NOTE: "apt_999" is intentionally NOT seeded -> use it to demonstrate 404.


class ApartmentStore:
    def __init__(self):
        self.reset()

    def reset(self):
        self._items = {a["id"]: a for a in _seed()}
        self._next_number = 1001

    def all(self) -> list:
        return list(self._items.values())

    def get(self, apt_id: str) -> Optional[dict]:
        return self._items.get(apt_id)

    def insert(self, owner_id: str, data: dict) -> dict:
        apt_id = f"apt_{self._next_number}"
        self._next_number += 1
        ts = now_iso()
        item = {"id": apt_id, "ownerId": owner_id, **data, "createdAt": ts, "updatedAt": ts}
        self._items[apt_id] = item
        return item

    def replace(self, apt_id: str, data: dict) -> dict:
        old = self._items[apt_id]
        item = {"id": apt_id, "ownerId": old["ownerId"], **data,
                "createdAt": old["createdAt"], "updatedAt": now_iso()}
        self._items[apt_id] = item
        return item

    def delete(self, apt_id: str) -> None:
        del self._items[apt_id]


def public_view(item: dict) -> dict:
    """Copy of an item that is safe to return (no shared mutable references)."""
    return copy.deepcopy(item)
