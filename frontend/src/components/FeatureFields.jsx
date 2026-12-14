import { LayoutGrid, MapPin, Sparkles } from "lucide-react";
import { AmenityPicker, Field, Stepper } from "./fields.jsx";

// Listing features used by the price model. Names and allowed values follow the
// columns of the Kaggle Airbnb dataset (see app/dataset_schema.py); the option
// lists come from GET /api/v1/options so they always match the backend.
// The optional host/review/location features (hostIsSuperhost, numberOfReviews,
// reviewScoresRating, latitude, longitude) have no inputs in the form; they keep
// their defaults, or the apartment's saved values when editing.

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

/** Use observed dataset combinations rather than guessing from name prefixes. */
export function propertyTypesFor(roomType, all, byRoom = {}) {
  return byRoom[roomType]?.length ? byRoom[roomType] : all;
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
  return e;
}

export default function FeatureFields({ idPrefix, values, onChange, errors = {}, options }) {
  const set = (key) => (value) => onChange(key, value);
  const allTypes = options?.propertyTypes || [FEATURE_DEFAULTS.propertyType];
  const roomTypes = options?.roomTypes || [FEATURE_DEFAULTS.roomType];
  const matchingTypes = propertyTypesFor(values.roomType, allTypes, options?.propertyTypesByRoom);

  const types = matchingTypes.includes(values.propertyType) ? matchingTypes : [values.propertyType, ...matchingTypes];

  function changeRoomType(roomType) {
    onChange("roomType", roomType);
    const allowed = propertyTypesFor(roomType, allTypes, options?.propertyTypesByRoom);
    if (!allowed.includes(values.propertyType)) onChange("propertyType", allowed[0]);
  }

  const isBaku = ["baku", "bakı", "baki", "баку"].includes(values.city.trim().toLowerCase());
  const cities = [...new Set([...(options?.cities || []), "Baku"])];
  const id = (name) => `${idPrefix}-${name}`;

  return (
    <>
      <fieldset className="group">
        <legend><MapPin className="icon" aria-hidden />Location</legend>
        <Field label="City" htmlFor={id("city")} error={errors.city}
          hint={errors.city ? undefined : "Choose a city, for example London, Amsterdam or Baku."}>
          <input id={id("city")} list={id("city-list")} value={values.city} placeholder="London"
            onChange={(e) => set("city")(e.target.value)} />
          <datalist id={id("city-list")}>
            {cities.map((c) => <option key={c} value={c} />)}
          </datalist>
        </Field>
      </fieldset>

      <fieldset className="group">
      <legend><LayoutGrid className="icon" aria-hidden />Space</legend>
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
          <Stepper label="guests" value={values.accommodates} min={1} max={isBaku ? 12 : 16} onChange={set("accommodates")} />
        </Field>
        <Field label="Bedrooms" error={errors.bedrooms}>
          <Stepper label="bedrooms" value={values.bedrooms} min={0} max={isBaku ? 5 : 50} onChange={set("bedrooms")} />
        </Field>
        <Field label="Beds" error={errors.beds}>
          <Stepper label="beds" value={values.beds} min={isBaku ? 1 : 0} max={isBaku ? 10 : 121} onChange={set("beds")} />
        </Field>
        <Field label="Bathrooms" error={errors.bathrooms}>
          <Stepper label="bathrooms" value={values.bathrooms} min={isBaku ? 0.5 : 0} max={isBaku ? 3 : 50} step={0.5} onChange={set("bathrooms")} />
        </Field>
      </div>
      </fieldset>

      <fieldset className="group">
        <legend><Sparkles className="icon" aria-hidden />Amenities</legend>
        {errors.amenities && <p className="field-error" role="alert">{errors.amenities}</p>}
        <AmenityPicker options={options?.amenities || []} value={values.amenities} onChange={set("amenities")} />
      </fieldset>
    </>
  );
}
