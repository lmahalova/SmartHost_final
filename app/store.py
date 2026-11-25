"""In-memory mock database. Resets every time the server restarts."""
import copy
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
    return [
        # User A
        apt("apt_101", "user-a", "Sunny flat near Fountain Square", "Baku", "Entire rental unit",
            "Entire home/apt", 4, 2, 2, 1.0, ["Wifi", "Kitchen", "Air conditioning"], 65.0,
            "Bright 2-bedroom flat in the city centre.", superhost=True, reviews=42, rating=4.8),
        apt("apt_102", "user-a", "Cosy studio by the Boulevard", "Baku", "Entire rental unit",
            "Entire home/apt", 2, 0, 1, 1.0, ["Wifi", "TV", "Waterfront"], 48.0, reviews=12, rating=4.6),
        apt("apt_103", "user-a", "Mountain loft in Gabala", "Gabala", "Entire loft",
            "Entire home/apt", 6, 3, 3, 2.0, ["Wifi", "Free parking on premises", "Patio or balcony", "Kitchen"],
            90.0, "Quiet loft with mountain views."),
        # User B
        apt("apt_201", "user-b", "Family house in Sheki", "Sheki", "Entire home",
            "Entire home/apt", 8, 4, 5, 2.0, ["Wifi", "Free parking on premises", "Kitchen", "Washer"],
            110.0, "Spacious house close to the old town.", reviews=27, rating=4.7),
        apt("apt_202", "user-b", "Modern apartment in Ganja", "Ganja", "Entire rental unit",
            "Entire home/apt", 3, 1, 2, 1.0, ["Wifi", "Elevator", "Air conditioning"], 55.0),
        # Administrator
        apt("apt_301", "admin", "Demo listing owned by admin", "Baku", "Entire rental unit",
            "Entire home/apt", 2, 1, 1, 1.0, ["Wifi"], None,
            "Used to demonstrate that admins own resources too."),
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
