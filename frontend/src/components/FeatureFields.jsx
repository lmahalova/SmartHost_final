import { AmenityPicker, Field, Stepper } from "./fields.jsx";

// Listing features used by the price model. Names and allowed values follow the
// columns of the Kaggle Airbnb dataset (see app/dataset_schema.py); the option
// lists come from GET /api/v1/options so they always match the backend.

export const FEATURE_DEFAULTS = {
  city: "",
  roomType: "Entire home/apt",
  propertyType: "Entire rental unit",
  accommodates: 2,
  bedrooms: 1,
  beds: 1,
  bathrooms: 1,
  amenities: ["Wifi"],
  hostIsSuperhost: false,
  numberOfReviews: 0,
  reviewScoresRating: "",
  latitude: "",
  longitude: "",
};

const ROOM_PREFIX = {
  "Entire home/apt": "Entire ",
  "Private room": "Private room",
  "Shared room": "Shared room",
  "Hotel room": "Room in ",
};

/** Property types that make sense for a room type (e.g. "Private room in home" for "Private room"). */
export function propertyTypesFor(roomType, all) {
  const prefix = ROOM_PREFIX[roomType];
  const matching = prefix ? all.filter((t) => t.startsWith(prefix)) : all;
  return matching.length ? matching : all;
}

/** Form state -> API fields (empty optional inputs become null). */
export function featurePayload(f) {
  const num = (v) => (v === "" || v === null || v === undefined ? null : Number(v));
  return {
    city: f.city.trim(),
    roomType: f.roomType,
    propertyType: f.propertyType,
    accommodates: f.accommodates,
    bedrooms: f.bedrooms,
    beds: f.beds,
    bathrooms: f.bathrooms,
    amenities: f.amenities,
    hostIsSuperhost: f.hostIsSuperhost,
    numberOfReviews: num(f.numberOfReviews) ?? 0,
    reviewScoresRating: num(f.reviewScoresRating),
    latitude: num(f.latitude),
    longitude: num(f.longitude),
  };
}

/** Apartment from the API -> form state. */
export function featuresFromApartment(apt) {
  const text = (v) => (v === null || v === undefined ? "" : v);
  return {
    city: apt.city,
    roomType: apt.roomType,
    propertyType: apt.propertyType,
    accommodates: apt.accommodates,
    bedrooms: apt.bedrooms,
    beds: apt.beds,
    bathrooms: apt.bathrooms,
    amenities: [...apt.amenities],
    hostIsSuperhost: apt.hostIsSuperhost,
    numberOfReviews: apt.numberOfReviews,
    reviewScoresRating: text(apt.reviewScoresRating),
    latitude: text(apt.latitude),
    longitude: text(apt.longitude),
  };
}

/** Client-side checks that mirror app/validation.py (the server stays the source of truth). */
export function validateFeatures(f) {
  const e = {};
  const city = f.city.trim();
  if (city.length < 2) e.city = "City must contain at least 2 characters.";
  else if (city.length > 60) e.city = "City must contain at most 60 characters.";
  const n = (v) => Number(v);
  if (f.numberOfReviews !== "" && (!Number.isInteger(n(f.numberOfReviews)) || n(f.numberOfReviews) < 0))
    e.numberOfReviews = "Number of reviews must be a whole number of 0 or more.";
  if (f.reviewScoresRating !== "" && !(n(f.reviewScoresRating) >= 0 && n(f.reviewScoresRating) <= 5))
    e.reviewScoresRating = "Rating must be between 0 and 5.";
  const hasLat = f.latitude !== "", hasLng = f.longitude !== "";
  if (hasLat !== hasLng) e[hasLat ? "longitude" : "latitude"] = "Enter both latitude and longitude.";
  if (hasLat && !(n(f.latitude) >= -90 && n(f.latitude) <= 90)) e.latitude = "Latitude must be between -90 and 90.";
  if (hasLng && !(n(f.longitude) >= -180 && n(f.longitude) <= 180)) e.longitude = "Longitude must be between -180 and 180.";
  return e;
}

export default function FeatureFields({ idPrefix, values, onChange, errors = {}, options }) {
  const set = (key) => (value) => onChange(key, value);
  const allTypes = options?.propertyTypes || [FEATURE_DEFAULTS.propertyType];
  const roomTypes = options?.roomTypes || [FEATURE_DEFAULTS.roomType];
  const types = propertyTypesFor(values.roomType, allTypes);

  function changeRoomType(roomType) {
    onChange("roomType", roomType);
    const allowed = propertyTypesFor(roomType, allTypes);
    if (!allowed.includes(values.propertyType)) onChange("propertyType", allowed[0]);
  }

  const id = (name) => `${idPrefix}-${name}`;
  const hasExtras = values.hostIsSuperhost || Number(values.numberOfReviews) > 0 ||
    values.reviewScoresRating !== "" || values.latitude !== "";

  return (
    <>
      <Field label="City" htmlFor={id("city")} error={errors.city}>
        <input id={id("city")} list={id("city-list")} value={values.city} placeholder="Baku"
          onChange={(e) => set("city")(e.target.value)} />
        <datalist id={id("city-list")}>
          {(options?.cities || []).map((c) => <option key={c} value={c} />)}
        </datalist>
      </Field>

      <div className="grid-2">
        <Field label="Room type" htmlFor={id("room")} error={errors.roomType}>
          <select id={id("room")} value={values.roomType} onChange={(e) => changeRoomType(e.target.value)}>
            {roomTypes.map((t) => <option key={t} value={t}>{t}</option>)}
          </select>
        </Field>
        <Field label="Property type" htmlFor={id("type")} error={errors.propertyType}>
          <select id={id("type")} value={values.propertyType} onChange={(e) => set("propertyType")(e.target.value)}>
            {types.map((t) => <option key={t} value={t}>{t}</option>)}
          </select>
        </Field>
      </div>

      <div className="grid-2">
        <Field label="Accommodates (guests)" error={errors.accommodates}>
          <Stepper label="guests" value={values.accommodates} min={1} max={16} onChange={set("accommodates")} />
        </Field>
        <Field label="Bedrooms" error={errors.bedrooms}>
          <Stepper label="bedrooms" value={values.bedrooms} min={0} max={10} onChange={set("bedrooms")} />
        </Field>
        <Field label="Beds" error={errors.beds}>
          <Stepper label="beds" value={values.beds} min={0} max={20} onChange={set("beds")} />
        </Field>
        <Field label="Bathrooms" error={errors.bathrooms}>
          <Stepper label="bathrooms" value={values.bathrooms} min={0} max={10} step={0.5} onChange={set("bathrooms")} />
        </Field>
      </div>

      <Field label="Amenities" error={errors.amenities}>
        <AmenityPicker options={options?.amenities || []} value={values.amenities} onChange={set("amenities")} />
      </Field>

      <details className="extras" open={hasExtras || undefined}>
        <summary>Host, reviews and location <span className="muted">(optional)</span></summary>
        <label className="check">
          <input type="checkbox" checked={values.hostIsSuperhost}
            onChange={(e) => set("hostIsSuperhost")(e.target.checked)} />
          I am a Superhost
        </label>
        <div className="grid-2">
          <Field label="Number of reviews" htmlFor={id("reviews")} error={errors.numberOfReviews}>
            <input id={id("reviews")} type="number" min="0" step="1" value={values.numberOfReviews}
              onChange={(e) => set("numberOfReviews")(e.target.value)} />
          </Field>
          <Field label="Review rating (0–5)" htmlFor={id("rating")} error={errors.reviewScoresRating}>
            <input id={id("rating")} type="number" min="0" max="5" step="0.01" placeholder="e.g. 4.8"
              value={values.reviewScoresRating} onChange={(e) => set("reviewScoresRating")(e.target.value)} />
          </Field>
          <Field label="Latitude" htmlFor={id("lat")} error={errors.latitude}>
            <input id={id("lat")} type="number" step="any" placeholder="40.3777"
              value={values.latitude} onChange={(e) => set("latitude")(e.target.value)} />
          </Field>
          <Field label="Longitude" htmlFor={id("lng")} error={errors.longitude}>
            <input id={id("lng")} type="number" step="any" placeholder="49.8920"
              value={values.longitude} onChange={(e) => set("longitude")(e.target.value)} />
          </Field>
        </div>
      </details>
    </>
  );
}
