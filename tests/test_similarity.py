"""FR-04: the "% match" of a similar listing is a real 0-100 similarity score."""
from app.pricing import _similarity

APARTMENT = {"city": "London", "roomType": "Entire home/apt", "propertyType": "Entire rental unit",
             "accommodates": 4, "bedrooms": 2, "beds": 2, "bathrooms": 1, "amenities": ["Wifi", "Kitchen"]}


def listing(**changes):
    base = {"city": "London", "roomType": "Entire home/apt", "propertyType": "Entire rental unit",
            "accommodates": 4, "bedrooms": 2, "beds": 2, "bathrooms": 1,
            # raw dataset names, as stored in market_listings
            "amenities": ["Wifi", "Kitchen", "Hangers", "Shampoo", "Coffee maker: drip coffee maker"]}
    return {**base, **changes}


def test_identical_listing_is_a_full_match_even_with_raw_amenity_names():
    # Hangers, Shampoo, coffee maker are not form amenities, so they must not lower the score.
    assert _similarity(APARTMENT, listing()) == 1.0


def test_score_is_between_zero_and_one():
    far = listing(city="Paris", roomType="Shared room", propertyType="Boat", accommodates=16,
                  bedrooms=9, beds=12, bathrooms=6, amenities=["Pool"])
    assert _similarity(APARTMENT, far) == 0.0


def test_each_difference_lowers_the_score():
    exact = _similarity(APARTMENT, listing())
    one_more_bedroom = _similarity(APARTMENT, listing(bedrooms=3))
    other_property_type = _similarity(APARTMENT, listing(propertyType="Entire condo"))
    missing_kitchen = _similarity(APARTMENT, listing(amenities=["Wifi"]))
    assert exact > one_more_bedroom
    assert exact > other_property_type
    assert exact > missing_kitchen


def test_room_type_matters_more_than_one_extra_guest():
    assert _similarity(APARTMENT, listing(accommodates=5)) > _similarity(APARTMENT, listing(roomType="Private room"))
