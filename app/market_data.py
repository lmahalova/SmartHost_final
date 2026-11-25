"""Reference market listings used by the baseline price estimator.

These records are a small, hand-made stand-in for the Kaggle "Airbnb Rental Price
Prediction" dataset (airbnb_train.csv). They use the same features and allowed
values as the dataset (see app/dataset_schema.py) and are read-only: they are NOT
apartments of any SmartHost user. They serve as "comparable listings" (FR-04) and
as the market reference for the price estimate (FR-03) until the trained ML model
is plugged in.
"""


def _l(id_, title, city, ptype, rtype, accommodates, beds_rooms, beds, baths, amenities,
       superhost, reviews, rating, price):
    return {
        "id": id_, "title": title, "city": city, "propertyType": ptype, "roomType": rtype,
        "accommodates": accommodates, "bedrooms": beds_rooms, "beds": beds, "bathrooms": baths,
        "amenities": amenities, "hostIsSuperhost": superhost, "numberOfReviews": reviews,
        "reviewScoresRating": rating, "latitude": None, "longitude": None, "nightlyPrice": price,
    }


MARKET_LISTINGS = [    _l('mkt_001', 'Guesthouse in Baku', 'Baku', 'Entire guesthouse', 'Entire home/apt', 2, 1, 1, 1.0, ['Wifi', 'Kitchen', 'Heating', 'Free parking on premises', 'Elevator', 'Self check-in'], False, 130, 4.81, 71.0),
    _l('mkt_002', 'Bright apartment in Baku', 'Baku', 'Entire rental unit', 'Entire home/apt', 2, 0, 1, 1.0, ['Wifi', 'Kitchen', 'Air conditioning', 'Heating', 'TV', 'Elevator', 'Self check-in'], True, 0, None, 72.0),
    _l('mkt_003', 'Modern condo in Baku', 'Baku', 'Entire condo', 'Entire home/apt', 4, 2, 3, 2.0, ['Wifi', 'Kitchen', 'Heating', 'Free parking on premises', 'Elevator', 'Gym', 'Dedicated workspace'], True, 27, 4.44, 106.0),
    _l('mkt_004', 'Family home in Baku', 'Baku', 'Entire home', 'Entire home/apt', 10, 5, 5, 1.0, ['Wifi', 'Heating', 'Dryer', 'TV', 'Self check-in', 'Patio or balcony'], False, 15, 4.22, 150.0),
    _l('mkt_005', 'Bright apartment in Baku', 'Baku', 'Entire rental unit', 'Entire home/apt', 2, 1, 1, 1.0, ['Wifi', 'Heating', 'TV', 'Hot tub', 'Dedicated workspace', 'Self check-in', 'Waterfront'], False, 130, 4.24, 82.0),
    _l('mkt_006', 'Bright apartment in Baku', 'Baku', 'Entire rental unit', 'Entire home/apt', 5, 2, 2, 2.5, ['Wifi', 'Kitchen', 'Air conditioning', 'Heating', 'Dedicated workspace', 'Self check-in', 'Patio or balcony'], True, 3, 4.74, 102.0),
    _l('mkt_007', 'Private room in condo in Baku', 'Baku', 'Private room in condo', 'Private room', 2, 1, 1, 1.0, ['Wifi', 'Washer', 'Dryer', 'TV', 'Free parking on premises', 'Elevator'], True, 46, 4.37, 63.0),
    _l('mkt_008', 'B&B room in Baku', 'Baku', 'Private room in bed and breakfast', 'Private room', 1, 1, 2, 1.0, ['Wifi', 'Heating', 'Washer', 'Patio or balcony'], False, 0, None, 50.0),
    _l('mkt_009', 'Modern condo in Baku', 'Baku', 'Entire condo', 'Entire home/apt', 2, 1, 1, 1.0, ['Wifi', 'Kitchen', 'Free parking on premises', 'Self check-in', 'Patio or balcony'], True, 8, 4.43, 69.0),
    _l('mkt_010', 'Villa with garden in Baku', 'Baku', 'Entire villa', 'Entire home/apt', 5, 2, 2, 1.0, ['Wifi', 'Kitchen', 'Heating', 'Dryer', 'Elevator', 'Dedicated workspace'], False, 0, None, 114.0),
    _l('mkt_011', 'Cottage in Baku', 'Baku', 'Entire cottage', 'Entire home/apt', 10, 5, 6, 1.0, ['Wifi', 'Kitchen', 'Heating', 'Dryer', 'Patio or balcony'], False, 130, 4.56, 161.0),
    _l('mkt_012', 'Bright apartment in Baku', 'Baku', 'Entire rental unit', 'Entire home/apt', 3, 0, 1, 1.0, ['Wifi', 'Kitchen', 'Heating'], False, 80, 4.56, 52.0),
    _l('mkt_013', 'Bright apartment in Baku', 'Baku', 'Entire rental unit', 'Entire home/apt', 4, 2, 2, 2.5, ['Wifi', 'Kitchen', 'Air conditioning', 'Heating', 'Elevator', 'Dedicated workspace', 'Self check-in', 'Patio or balcony', 'Waterfront'], False, 3, 4.99, 127.0),
    _l('mkt_014', 'Private room in family home in Baku', 'Baku', 'Private room in home', 'Private room', 1, 1, 1, 1.0, ['Wifi', 'Kitchen', 'Air conditioning', 'Heating', 'TV', 'Free parking on premises', 'Gym', 'Self check-in', 'Patio or balcony'], False, 130, 4.89, 82.0),
    _l('mkt_015', 'B&B room in Gabala', 'Gabala', 'Private room in bed and breakfast', 'Private room', 3, 1, 1, 1.0, ['Wifi', 'Air conditioning', 'Heating', 'Washer', 'Free parking on premises', 'Gym'], False, 0, None, 55.0),
    _l('mkt_016', 'B&B room in Gabala', 'Gabala', 'Private room in bed and breakfast', 'Private room', 2, 1, 1, 1.0, ['Air conditioning', 'Heating', 'Dryer', 'TV', 'Free parking on premises', 'Elevator', 'Self check-in'], False, 27, 4.74, 55.0),
    _l('mkt_017', 'Bright apartment in Gabala', 'Gabala', 'Entire rental unit', 'Entire home/apt', 2, 1, 1, 1.0, ['Wifi', 'Kitchen', 'Air conditioning', 'Heating', 'Washer', 'Dryer', 'TV', 'Free parking on premises', 'Dedicated workspace', 'Self check-in', 'Patio or balcony'], True, 0, None, 80.0),
    _l('mkt_018', 'Bright apartment in Gabala', 'Gabala', 'Entire rental unit', 'Entire home/apt', 4, 2, 2, 2.0, ['Wifi', 'Heating'], False, 130, 4.31, 80.0),
    _l('mkt_019', 'Bright apartment in Gabala', 'Gabala', 'Entire rental unit', 'Entire home/apt', 6, 3, 3, 1.5, ['Wifi', 'Kitchen', 'Air conditioning', 'Heating', 'Washer', 'Dedicated workspace', 'Self check-in'], False, 3, 4.34, 92.0),
    _l('mkt_020', 'Design loft in Gabala', 'Gabala', 'Entire loft', 'Entire home/apt', 4, 2, 2, 2.5, ['Wifi', 'Kitchen', 'Heating', 'Free parking on premises'], True, 80, 4.57, 113.0),
    _l('mkt_021', 'Private room in condo in Sheki', 'Sheki', 'Private room in condo', 'Private room', 2, 1, 1, 1.0, ['Wifi', 'Air conditioning', 'Heating', 'Washer', 'Self check-in', 'Patio or balcony'], False, 27, 4.3, 41.0),
    _l('mkt_022', 'Guest suite in Sheki', 'Sheki', 'Entire guest suite', 'Entire home/apt', 5, 3, 3, 2.5, ['Wifi', 'Kitchen', 'Heating', 'Dryer', 'Dedicated workspace', 'Patio or balcony'], True, 8, 4.23, 99.0),
    _l('mkt_023', 'Shared room in Sheki', 'Sheki', 'Shared room in rental unit', 'Shared room', 1, 1, 1, 1.0, ['Wifi', 'Air conditioning', 'Heating', 'Washer', 'Dryer', 'TV', 'Free parking on premises', 'Dedicated workspace'], True, 15, 4.4, 41.0),
    _l('mkt_024', 'Private room in condo in Sheki', 'Sheki', 'Private room in condo', 'Private room', 1, 1, 1, 1.0, ['Wifi', 'Heating', 'Washer', 'Elevator', 'Dedicated workspace'], True, 46, 4.37, 45.0),
    _l('mkt_025', 'Hotel room in Sheki', 'Sheki', 'Room in hotel', 'Hotel room', 2, 1, 1, 1.0, ['Wifi', 'Air conditioning', 'Heating', 'TV', 'Elevator', 'Dedicated workspace', 'Self check-in', 'Patio or balcony'], False, 27, 4.69, 50.0),
    _l('mkt_026', 'Guest suite in Ganja', 'Ganja', 'Entire guest suite', 'Entire home/apt', 5, 3, 3, 1.0, ['Wifi', 'Kitchen', 'Heating', 'Washer', 'Dryer', 'Elevator', 'Patio or balcony'], False, 46, 4.32, 73.0),
    _l('mkt_027', 'Design loft in Ganja', 'Ganja', 'Entire loft', 'Entire home/apt', 6, 3, 4, 2.5, ['Wifi', 'Kitchen', 'Air conditioning', 'Heating', 'Dryer', 'Free parking on premises', 'Pool', 'Elevator', 'Self check-in', 'Patio or balcony'], False, 46, 4.25, 159.0),
    _l('mkt_028', 'Bright apartment in Ganja', 'Ganja', 'Entire rental unit', 'Entire home/apt', 6, 3, 4, 2.5, ['Wifi', 'Heating', 'Washer', 'Dryer', 'TV', 'Elevator', 'Dedicated workspace', 'Self check-in', 'Patio or balcony'], True, 46, 4.32, 107.0),
    _l('mkt_029', 'Bright apartment in Ganja', 'Ganja', 'Entire rental unit', 'Entire home/apt', 4, 2, 3, 1.5, ['Wifi', 'Kitchen', 'Air conditioning', 'Heating', 'Hot tub', 'Dedicated workspace'], False, 130, 4.22, 96.0),
    _l('mkt_030', 'Townhouse in Ganja', 'Ganja', 'Entire townhouse', 'Entire home/apt', 4, 2, 3, 1.0, ['Wifi', 'Air conditioning', 'Dryer', 'Free parking on premises', 'Pool', 'Elevator', 'Patio or balcony'], True, 0, None, 97.0),
    _l('mkt_031', 'Private room in condo in Quba', 'Quba', 'Private room in condo', 'Private room', 1, 1, 1, 1.0, ['Wifi', 'Heating', 'Free parking on premises', 'Dedicated workspace'], False, 0, None, 37.0),
    _l('mkt_032', 'Guesthouse in Quba', 'Quba', 'Entire guesthouse', 'Entire home/apt', 6, 3, 3, 2.0, ['Wifi', 'Kitchen', 'Washer', 'Dryer', 'TV', 'Free parking on premises', 'Dedicated workspace', 'Patio or balcony'], False, 130, 4.36, 106.0),
    _l('mkt_033', 'Family home in Quba', 'Quba', 'Entire home', 'Entire home/apt', 10, 5, 5, 2.0, ['Wifi', 'Air conditioning', 'Heating', 'Dryer', 'Free parking on premises', 'Dedicated workspace', 'Patio or balcony'], False, 46, 4.32, 132.0),
    _l('mkt_034', 'Villa with garden in Quba', 'Quba', 'Entire villa', 'Entire home/apt', 10, 5, 5, 2.0, ['Wifi', 'Air conditioning', 'Heating', 'Dryer', 'Self check-in', 'Patio or balcony'], True, 46, 4.82, 195.0),
    _l('mkt_035', 'Private room in condo in Lankaran', 'Lankaran', 'Private room in condo', 'Private room', 2, 1, 2, 1.0, ['Wifi', 'Kitchen', 'Heating', 'Dryer', 'Elevator', 'Gym', 'Self check-in', 'Patio or balcony', 'Waterfront'], True, 3, 4.78, 80.0),
    _l('mkt_036', 'Bright apartment in Lankaran', 'Lankaran', 'Entire rental unit', 'Entire home/apt', 3, 1, 1, 1.0, ['Wifi', 'Washer', 'Dryer', 'Elevator', 'Self check-in'], True, 8, 4.27, 49.0),
    _l('mkt_037', 'Bright apartment in Lankaran', 'Lankaran', 'Entire rental unit', 'Entire home/apt', 7, 3, 3, 1.0, ['Wifi', 'Kitchen', 'Heating', 'Self check-in'], False, 3, 4.27, 81.0),
    _l('mkt_038', 'Bright apartment in Lankaran', 'Lankaran', 'Entire rental unit', 'Entire home/apt', 1, 0, 1, 1.0, ['Wifi', 'Kitchen', 'Heating'], False, 0, None, 32.0),
    _l('mkt_039', 'Private room in flat in Shamakhi', 'Shamakhi', 'Private room in rental unit', 'Private room', 1, 1, 1, 1.0, ['Wifi', 'Kitchen', 'Air conditioning', 'Heating', 'Free parking on premises'], False, 80, 4.8, 54.0),
    _l('mkt_040', 'Private room in family home in Shamakhi', 'Shamakhi', 'Private room in home', 'Private room', 2, 1, 1, 1.0, ['Wifi', 'Kitchen', 'Air conditioning', 'Heating'], False, 8, 4.24, 34.0),
    _l('mkt_041', 'Bright apartment in Shamakhi', 'Shamakhi', 'Entire rental unit', 'Entire home/apt', 1, 1, 1, 1.0, ['Wifi', 'Kitchen', 'Heating', 'Washer', 'Free parking on premises', 'Dedicated workspace'], True, 27, 4.78, 70.0),
    _l('mkt_042', 'Townhouse in Shamakhi', 'Shamakhi', 'Entire townhouse', 'Entire home/apt', 4, 2, 2, 1.5, ['Wifi', 'Kitchen', 'Heating', 'TV', 'Free parking on premises', 'Elevator', 'Dedicated workspace', 'Self check-in', 'Patio or balcony'], True, 27, 4.35, 100.0),
]
