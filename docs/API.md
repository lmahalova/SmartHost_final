# SmartHost API Documentation (v1)

Base URL (local): `http://127.0.0.1:8000`  ·  Swagger UI: `/docs`

**Main resource:** `apartments` — an apartment a host wants to price.
All JSON responses use the envelope described below. Mock data lives in memory and resets on restart.

## 1. Authentication & authorization

Register or log in (section 4.0) to get a **bearer token**, then send it on every protected request:

```http
Authorization: Bearer <token>
```

**Roles**

| Role | Who | Apartments | Price estimates |
|---|---|---|---|
| `host` | Property owner | Sees and **creates / updates / deletes only their own** apartments | Own apartments + free-form estimator (`POST /estimates`) |
| `user` | Guest browsing listings | Sees **all** apartments, read-only; any create / update / delete → `403` | Estimated price of any apartment (`GET /apartments/{id}/estimate`); no free-form estimator (`403`) |
| `admin` | Administrator | Sees and changes **all** apartments | Everything |

Anyone can register as `host` or `user`; `admin` cannot be registered.

**Demo accounts** (seeded on every start, password `demo1234`). Their predefined tokens from Assignment 2 still work,
so the Postman collection does not need to log in first:

| Account | Email | Role | Predefined token | `ownerId` |
|---|---|---|---|---|
| Host A | `host.a@smarthost.test` | host | `user-a-token` | `user-a` |
| Host B | `host.b@smarthost.test` | host | `user-b-token` | `user-b` |
| Demo Guest | `guest@smarthost.test` | user | `guest-token` | – |
| Administrator | `admin@smarthost.test` | admin | `admin-token` | `admin` |

Accounts and session tokens are stored in memory, like the apartments: registered accounts and login sessions are
lost when the server restarts (the frontend then asks to log in again). Passwords are stored only as salted
PBKDF2-SHA256 hashes and are never returned.

`GET /api/v1/greeting`, `GET /api/v1/options`, `POST /api/v1/auth/register` and `POST /api/v1/auth/login` are public.

**Design decision — 404 instead of 403 for other hosts' apartments.** When a host requests, updates or deletes an
apartment owned by someone else, the API returns `404 Not Found` with the same message as for an id that does not
exist. This avoids leaking which ids exist. `403 Forbidden` is used when a host requests another owner's data through
the `ownerId` list filter, and for **every** write by a `user` account (a role problem, not a hidden resource).

## 2. Response envelope

Success:
```json
{ "success": true, "message": "…", "data": { }, "meta": { } }
```
`data` is an object, an array, or `null` (delete). `meta` (`total`, `page`, `perPage`) appears on lists only.

Error:
```json
{ "success": false, "error": { "code": "VALIDATION_ERROR", "message": "…", "details": [ { "field": "title", "message": "…" } ] } }
```
`details` appears only for `VALIDATION_ERROR` and `SERVICE_UNAVAILABLE`. Errors never contain stack traces, paths or internal details.

### Error codes

| Code | HTTP | When |
|---|---:|---|
| `VALIDATION_ERROR` | 400 | Missing/invalid/unknown field, bad query parameter |
| `INVALID_JSON` | 400 | Body empty, not valid JSON, or not a JSON object |
| `UNAUTHORIZED` | 401 | Token missing, malformed header, invalid or expired token (response has `WWW-Authenticate: Bearer`); wrong email or password on login |
| `FORBIDDEN` | 403 | Host uses `ownerId` filter for another owner; a `user` account tries to create / update / delete an apartment or use `POST /estimates` |
| `NOT_FOUND` | 404 | Unknown id, apartment owned by someone else (hosts), or unknown route |
| `METHOD_NOT_ALLOWED` | 405 | e.g. `PATCH /apartments/{id}`, `DELETE /apartments` (response has `Allow` header) |
| `CONFLICT` | 409 | Same owner already has an apartment with this title (case-insensitive); registering an email that already has an account |
| `INTERNAL_ERROR` | 500 | Unexpected failure (generic message only). The response has an `X-Request-ID` header; the same ID appears in the developers' Telegram alert (README, section 10) |
| `SERVICE_UNAVAILABLE` | 503 | `GET /health` only: the database did not answer the health check (README, section 10) |

**Order of checks:** 401 → 404 (id/ownership) → 400 (body) → 409.

## 3. The apartment object

The listing features use the **same columns and values as the Kaggle dataset** the price model is trained on
([Airbnb Rental Price Prediction](https://www.kaggle.com/competitions/rental-price-predict/data), `airbnb_train.csv`).
JSON field names stay camelCase like the rest of the API; the **Dataset column** column shows the exact CSV column.
The single source of truth for names and allowed values is `app/dataset_schema.py`.

| Field | Dataset column | Type | Rules |
|---|---|---|---|
| `id` | – | string | read-only, e.g. `apt_101` |
| `ownerId` | – | string | read-only; set from the token on create; never changes |
| `title` | `name` | string | **required**, 3–100 chars (trimmed); unique per owner (case-insensitive) |
| `city` | `city` | string | **required**, 2–60 chars |
| `propertyType` | `property_type` | string | **required**, one of the values in the table below |
| `roomType` | `room_type` | string | **required**, one of `Entire home/apt`, `Private room`, `Shared room`, `Hotel room` |
| `accommodates` | `accommodates` | integer | **required**, 1–16 (number of guests) |
| `bedrooms` | `bedrooms` | integer | **required**, 0–10 |
| `beds` | `beds` | integer | **required**, 0–20 |
| `bathrooms` | `bathrooms` | number | **required**, 0–10, whole or half (`1`, `1.5`) |
| `amenities` | `amenities` | string[] | optional, default `[]`; values from the table below; duplicates removed |
| `hostIsSuperhost` | `host_is_superhost` | boolean | optional, default `false` (sent to the model as `"t"` / `"f"` like the dataset) |
| `numberOfReviews` | `number_of_reviews` | integer | optional, default `0`, 0–100000 |
| `reviewScoresRating` | `review_scores_rating` | number \| null | optional, 0–5 |
| `latitude`, `longitude` | `latitude`, `longitude` | number \| null | optional, −90…90 / −180…180, **send both or neither** |
| `description` | `description` | string \| null | optional, ≤ 500 chars |
| `nightlyPrice` | `price` (target) | number \| null | optional, 1–10000 (USD), owner's current price |
| `createdAt`, `updatedAt` | – | string | read-only, ISO-8601 UTC |

Allowed values (standard Inside Airbnb values; check them against `airbnb_train.csv` when it is downloaded):

| Field | Values |
|---|---|
| `propertyType` | `Entire rental unit`, `Entire home`, `Entire condo`, `Entire serviced apartment`, `Entire loft`, `Entire townhouse`, `Entire guest suite`, `Entire guesthouse`, `Entire villa`, `Entire cottage`, `Private room in rental unit`, `Private room in home`, `Private room in condo`, `Private room in bed and breakfast`, `Shared room in rental unit`, `Shared room in hostel`, `Room in hotel`, `Room in boutique hotel`, `Room in aparthotel` |
| `amenities` | `Wifi`, `Kitchen`, `Air conditioning`, `Heating`, `Washer`, `Dryer`, `TV`, `Free parking on premises`, `Pool`, `Hot tub`, `Elevator`, `Gym`, `Dedicated workspace`, `Self check-in`, `Patio or balcony`, `Waterfront` |

Dataset columns that a host cannot know for a new listing (`host_id`, `host_since`, `availability_*`,
`first_review`, `last_review`, `estimated_occupancy_l365d`, `estimated_revenue_l365d`, …) are not collected.

Sending `id`, `ownerId`, `createdAt`, `updatedAt` or any unknown field → `400 VALIDATION_ERROR`.
Booleans are not accepted as numbers; numbers sent as strings are rejected.

---

## 4. Endpoints

### 4.0 Accounts: register, log in, me, log out

**`POST /api/v1/auth/register`** (public). Body:

| Field | Type | Rules |
|---|---|---|
| `name` | string | **required**, 2–60 chars |
| `email` | string | **required**, valid email, unique (case-insensitive) |
| `password` | string | **required**, 8–128 chars, must contain letters and numbers |
| `role` | string | **required**, `host` or `user` |

Success `201`: `data` = `{ "user": { "id", "name", "email", "role" }, "token": "<bearer token>" }` (the new account is
logged in). Errors: `400 INVALID_JSON`, `400 VALIDATION_ERROR`, `409 CONFLICT` (email already registered).

```bash
curl -X POST http://127.0.0.1:8000/api/v1/auth/register -H "Content-Type: application/json" \
  -d '{"name":"Aysel Mammadova","email":"aysel@example.com","password":"secret123","role":"host"}'
```
```json
{
  "success": true,
  "message": "Account created successfully.",
  "data": { "user": { "id": "usr_1001", "name": "Aysel Mammadova", "email": "aysel@example.com", "role": "host" },
            "token": "pX3…" }
}
```

**`POST /api/v1/auth/login`** (public). Body `{ "email": "...", "password": "..." }`. Success `200`: same `data` as
register. Errors: `400 VALIDATION_ERROR` (missing fields), `401 UNAUTHORIZED` "Invalid email or password." (the same
message for an unknown email and a wrong password, so emails cannot be probed).

**`GET /api/v1/auth/me`** (token). Success `200`: `data` = `{ "id", "name", "email", "role" }`. Errors: `401`.

**`POST /api/v1/auth/logout`** (token). Ends the session: the token stops working. Success `200`, `data: null`.
Predefined demo tokens stay valid. Errors: `401`.

### 4.1 `GET /api/v1/greeting` — HTML welcome page
- **Auth:** none. **Response:** `200`, `Content-Type: text/html; charset=utf-8`.
- Shows project info, team (name, student ID, contribution), every endpoint, and API status/version.

### 4.2 `GET /api/v1/apartments` — list
- **Headers:** `Authorization: Bearer <token>` (any role). Hosts get only their own; users and admin get all.
- **Query parameters** (all optional; unknown ones are rejected):

| Param | Type | Default | Rule |
|---|---|---|---|
| `page` | int | 1 | ≥ 1 |
| `perPage` | int | 10 | 1–50 |
| `city` | string | – | case-insensitive exact match |
| `propertyType` | string | – | one of the allowed property types (URL-encode spaces) |
| `roomType` | string | – | one of the allowed room types, e.g. `Entire%20home%2Fapt` |
| `minAccommodates` | int | – | 1–16; `accommodates >= minAccommodates` |
| `ownerId` | string | – | admin and users: any owner. Host: only their own id, otherwise `403` |

- **Success `200`** — data array + `meta`.
- **Errors:** `401 UNAUTHORIZED`, `400 VALIDATION_ERROR` (bad query), `403 FORBIDDEN`, `405` for unsupported methods.

```bash
curl "http://127.0.0.1:8000/api/v1/apartments?perPage=1" -H "Authorization: Bearer user-a-token"
```
```json
{
  "success": true,
  "message": "Apartments retrieved successfully.",
  "data": [
    { "id": "apt_101", "ownerId": "user-a", "title": "Sunny flat near Vondelpark", "city": "Amsterdam",
      "propertyType": "Entire rental unit", "roomType": "Entire home/apt", "accommodates": 4,
      "bedrooms": 2, "beds": 2, "bathrooms": 1.0, "amenities": ["Wifi", "Kitchen", "Air conditioning"],
      "hostIsSuperhost": true, "numberOfReviews": 42, "reviewScoresRating": 4.8, "latitude": null, "longitude": null,
      "description": "Bright 2-bedroom flat in the city centre.", "nightlyPrice": 65.0,
      "createdAt": "2026-10-01T09:00:00Z", "updatedAt": "2026-10-01T09:00:00Z" }
  ],
  "meta": { "total": 3, "page": 1, "perPage": 1 }
}
```

### 4.3 `GET /api/v1/apartments/{id}` — get one
- **Headers:** `Authorization: Bearer <token>`. **Path:** `id` (e.g. `apt_101`).
- **Success `200`** — apartment object.
- **Errors:** `401 UNAUTHORIZED`; `404 NOT_FOUND` (does not exist, or owned by another user and caller is not admin).

```bash
curl http://127.0.0.1:8000/api/v1/apartments/apt_201 -H "Authorization: Bearer user-a-token"
```
```json
{ "success": false, "error": { "code": "NOT_FOUND", "message": "Apartment 'apt_201' was not found." } }
```

### 4.4 `POST /api/v1/apartments` — create
- **Headers:** `Authorization: Bearer <token>`, `Content-Type: application/json`. **Body:** see section 3.
- Owner is always the caller (the admin creates admin-owned apartments).
- **Success `201`** + `Location: /api/v1/apartments/{id}` header.
- **Errors:** `401 UNAUTHORIZED`; `400 INVALID_JSON`; `400 VALIDATION_ERROR` (with `details`); `409 CONFLICT`.

```bash
curl -X POST http://127.0.0.1:8000/api/v1/apartments \
  -H "Authorization: Bearer user-a-token" -H "Content-Type: application/json" \
  -d '{"title":"Balcony studio","city":"Baku","propertyType":"Entire rental unit","roomType":"Entire home/apt","accommodates":2,"bedrooms":0,"beds":1,"bathrooms":1,"amenities":["Wifi","Patio or balcony"],"nightlyPrice":52.5}'
```
```json
{
  "success": true,
  "message": "Apartment created successfully.",
  "data": { "id": "apt_1001", "ownerId": "user-a", "title": "Balcony studio", "city": "Baku",
            "propertyType": "Entire rental unit", "roomType": "Entire home/apt", "accommodates": 2,
            "bedrooms": 0, "beds": 1, "bathrooms": 1.0, "amenities": ["Wifi", "Patio or balcony"],
            "hostIsSuperhost": false, "numberOfReviews": 0, "reviewScoresRating": null,
            "latitude": null, "longitude": null, "description": null, "nightlyPrice": 52.5,
            "createdAt": "2026-11-25T12:38:57Z", "updatedAt": "2026-11-25T12:38:57Z" }
}
```
Validation failure example (`400`), body `{"title":"ab","guests":"2","color":"red"}` (long lists shortened with `…`):
```json
{
  "success": false,
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "The request contains invalid or missing fields.",
    "details": [
      { "field": "guests", "message": "Unknown field. Allowed fields: title, city, propertyType, roomType, accommodates, bedrooms, beds, bathrooms, amenities, hostIsSuperhost, numberOfReviews, reviewScoresRating, latitude, longitude, description, nightlyPrice." },
      { "field": "color", "message": "Unknown field. Allowed fields: …" },
      { "field": "title", "message": "Title is required and must contain at least 3 characters." },
      { "field": "city", "message": "City is required and must contain at least 2 characters." },
      { "field": "propertyType", "message": "Property type is required and must be one of: Entire rental unit, Entire home, …" },
      { "field": "roomType", "message": "Room type is required and must be one of: Entire home/apt, Private room, Shared room, Hotel room." },
      { "field": "accommodates", "message": "Accommodates is required and must be an integer between 1 and 16." },
      { "field": "bedrooms", "message": "Bedrooms is required and must be an integer between 0 and 10." },
      { "field": "beds", "message": "Beds is required and must be an integer between 0 and 20." },
      { "field": "bathrooms", "message": "Bathrooms is required and must be a number between 0 and 10." }
    ]
  }
}
```

### 4.5 `PUT /api/v1/apartments/{id}` — replace
- **Headers:** `Authorization: Bearer <token>`, `Content-Type: application/json`. **Path:** `id`. **Body:** full apartment (same rules as POST).
- `PUT` **replaces** the apartment: optional fields not sent (`amenities`, `hostIsSuperhost`, `numberOfReviews`,
  `reviewScoresRating`, `latitude`, `longitude`, `description`, `nightlyPrice`) are reset to their defaults.
  `id`, `ownerId`, `createdAt` are preserved (admin editing a user's apartment does not change its owner).
- **Success `200`** — updated apartment.
- **Errors:** `401`; `404 NOT_FOUND`; `400 INVALID_JSON`; `400 VALIDATION_ERROR`; `409 CONFLICT` (title already used by the same owner on another apartment).

```bash
curl -X PUT http://127.0.0.1:8000/api/v1/apartments/apt_101 \
  -H "Authorization: Bearer user-a-token" -H "Content-Type: application/json" \
  -d '{"title":"Sunny flat (renovated)","city":"Baku","propertyType":"Entire rental unit","roomType":"Entire home/apt","accommodates":4,"bedrooms":2,"beds":2,"bathrooms":1,"nightlyPrice":72}'
```
Response `200`: `{"success": true, "message": "Apartment updated successfully.", "data": { …updated apartment… }}`

### 4.6 `DELETE /api/v1/apartments/{id}` — delete
- **Headers:** `Authorization: Bearer <token>`. **Path:** `id`.
- **Success `200`:** `{ "success": true, "message": "Apartment deleted successfully.", "data": null }`
- **Errors:** `401`; `404 NOT_FOUND`.

---

### 4.7 `POST /api/v1/estimates` — estimate a nightly price
Estimates a fair nightly price for apartment details that do not have to be saved. The frontend uses it for the
price estimator and the live **what-if analysis** (each change in the form sends a new request).

- **Headers:** `Authorization: Bearer <token>` (host or admin; `user` accounts get `403`), `Content-Type: application/json`.
- **Body:**

| Field | Type | Rules |
|---|---|---|
| `city`, `propertyType`, `roomType`, `accommodates`, `bedrooms`, `beds`, `bathrooms` | | **required**, same rules as the apartment object |
| `amenities`, `hostIsSuperhost`, `numberOfReviews`, `reviewScoresRating`, `latitude`, `longitude` | | optional, same rules and defaults as the apartment object |
| `season` | string | optional, `low` \| `mid` \| `high` (default `mid`) |
| `nightlyPrice` | number \| null | optional, 1–10000. If sent, the response says whether it is fair. |

- **Success `200`** — the estimate object:

| Field | Meaning |
|---|---|
| `estimatedPrice` | Predicted nightly price from the trained LightGBM model, in **dataset price units** (rounded) |
| `currency`, `inferredCurrency`, `currencyVerified` | `"UNVERIFIED"`, the city's likely local currency (e.g. `GBP` for London, or `null`), and `false`. Values are never converted (see `docs/CURRENCY_DISPLAY.md`) |
| `priceRange` | `{min, max}`: an indicative range. With imported listings it comes from how much the comparables disagree (±10% to ±35%); without them it is ±20% of the prediction |
| `confidence` | `high` / `medium` / `low`, from how similar the comparables are; `medium` when only the model is available |
| `factors[]` | `{feature, label, impact}`: the model's contribution of each feature (TreeSHAP), starting with the `modelBase` baseline. Contributions, not causal effects |
| `comparables[]` | up to 5 most similar historical Kaggle listings in the same city, with a `similarity` score (0–100: weighted share of matching city, room type, property type, guests, bedrooms, beds, bathrooms and amenities; 100 = identical), most similar first; empty when no listings are imported |
| `marketDataAvailable`, `marketDataNote` | `false` plus the reason (e.g. "Market database is empty. Run the dataset import.") when the estimate had no historical listings to use |
| `suggestions[]` | FR-07: up to 3 amenities the host does not have yet, with the model's predicted `estimatedIncrease` if that one amenity were added (what-if prediction, not a guarantee). Location- or building-bound amenities (`Waterfront`, `Elevator`) are never suggested |
| `summary` | plain-language summary of the model contributions: written by Google Gemini (FR-05) when `GEMINI_API_KEY` is set, otherwise a template |
| `summarySource` | `ai` (Gemini wrote `summary`) or `template` (no key, the per-minute limit was reached, or Gemini failed) |
| `currentPrice`, `priceStatus` | the sent `nightlyPrice`; `priceStatus` is `null` because comparing a USD price with unverified dataset units is disabled |
| `model` | `{name, note}`, e.g. `smarthost-lgbm-v2-core` (or `-extended` when Superhost / reviews are given) |
| `input` | the features that were used (API field names) |
| `modelInput` | the same features keyed by **dataset column name** (`property_type`, `room_type`, `host_is_superhost` as `"t"`/`"f"`, …) |

- **Errors:** `401 UNAUTHORIZED`; `403 FORBIDDEN` (`user` account); `400 INVALID_JSON`; `400 VALIDATION_ERROR` (with
  `details`, including a `city` that is not one of the dataset's locations).

```bash
curl -X POST http://127.0.0.1:8000/api/v1/estimates \
  -H "Authorization: Bearer user-a-token" -H "Content-Type: application/json" \
  -d '{"city":"London","propertyType":"Entire rental unit","roomType":"Entire home/apt","accommodates":4,"bedrooms":2,"beds":2,"bathrooms":1,"amenities":["Wifi","Kitchen"]}'
```
Response on a fresh clone (built-in market sample, no import; values shortened with `…`):
```json
{
  "success": true,
  "message": "Price estimated successfully.",
  "data": {
    "estimatedPrice": 194.0, "currency": "UNVERIFIED", "inferredCurrency": "GBP", "currencyVerified": false,
    "priceRange": { "min": 168.0, "max": 220.0 }, "season": "mid", "confidence": "high",
    "factors": [ { "feature": "modelBase", "label": "Model baseline", "impact": 207.2 },
                 { "feature": "city", "label": "Location", "impact": 5.54 }, "…" ],
    "comparables": [ { "id": "mkt_…", "title": "Cosy and Spacious Home", "city": "London", "nightlyPrice": 210.0,
                       "similarity": 85, "…": "…" }, "…" ],
    "marketDataAvailable": true, "marketDataNote": null,
    "suggestions": [ { "amenity": "Air conditioning", "label": "Air conditioning", "estimatedIncrease": 71.0 },
                     { "amenity": "Dryer", "label": "Dryer", "estimatedIncrease": 57.0 }, "…" ],
    "summary": "Entire rental unit (Entire home/apt) in London for 4 guests: estimated at about 194 dataset price units per night, using a trained LightGBM model. …",
    "currentPrice": null, "priceStatus": null,
    "model": { "name": "smarthost-lgbm-v2-core", "note": "Trained LightGBM on historical Kaggle prices; …" },
    "input": { "city": "London", "…": "…" },
    "modelInput": { "city": "London", "property_type": "Entire rental unit", "room_type": "Entire home/apt", "…": "…" }
  }
}
```
`comparables` come from the built-in sample of Kaggle training listings (`data/sample/market_sample.csv.gz`, loaded
automatically into an empty market table), or from all training listings after the optional full import
(`python -m scripts.split_dataset`, then `python -m scripts.import_listings`). If no market listings exist at all
(for example the sample is switched off with `SMARTHOST_MARKET_SAMPLE=off`), the estimate still works from the
model: `comparables` is `[]`, `marketDataAvailable` is `false` with the reason in `marketDataNote`, the range is
±20% of the prediction and `confidence` is `medium`.

**How the estimate is made** (`app/pricing.py`, models in `models/`, see `docs/ML_INTEGRATION.md`). The trained
LightGBM model predicts the price from the features alone; `factors` are its TreeSHAP contributions, and
`suggestions` re-run the model with each missing amenity added. The historical Kaggle listings in SQLite are only
context: similar listings and the range.

### 4.8 `GET /api/v1/apartments/{id}/estimate` — estimate a saved apartment
- **Headers:** `Authorization: Bearer <token>`. **Path:** `id`. **Query:** optional `season` (`low` | `mid` | `high`).
- Same rules as `GET /apartments/{id}`: a host gets `404` for another host's apartment; users may view the estimate
  of any apartment.
- **Success `200`** — the estimate object (4.7) plus `apartmentId`. `currentPrice` / `priceStatus` compare the
  apartment's saved `nightlyPrice` with the estimate.
- **Errors:** `401`; `404 NOT_FOUND`; `400 VALIDATION_ERROR` (unknown query parameter or invalid `season`).

```bash
curl "http://127.0.0.1:8000/api/v1/apartments/apt_101/estimate?season=high" -H "Authorization: Bearer user-a-token"
```

### 4.8b Saved estimates — `/api/v1/saved-estimates`

`POST /estimates` saves nothing, because the estimator calls it on every change in the form. A host saves an estimate
on purpose; it is stored in the `price_estimates` table with a copy of the inputs, so it still makes sense after
the apartment changes. The server calculates the price again from the inputs: a saved price always comes from the model.

| Method | Path | Result |
|---|---|---|
| POST | `/api/v1/saved-estimates` | `201 Created`, `Location: /api/v1/saved-estimates/{id}`. Body: the same fields as `POST /estimates`, plus optional `apartmentId` (one of the host's apartments) |
| GET | `/api/v1/saved-estimates` | `200`, newest first; `meta.total` |
| GET | `/api/v1/saved-estimates/{id}` | `200` |
| DELETE | `/api/v1/saved-estimates/{id}` | `200` |

Saved estimate object: `id`, `userId`, `apartmentId` (`null` if none, or if that apartment was deleted), `input`,
`season`, `estimatedPrice`, `priceRange` (`min`, `max`), `currency`, `modelVersion`, `createdAt`.

- **Who:** hosts see and delete only their own (someone else's answers `404`, like apartments); admins see all;
  `user` accounts get `403`; no token `401`.
- **Errors:** `400 VALIDATION_ERROR` (same rules as `POST /estimates`); `404` for an unknown id or another host's
  `apartmentId`.

```bash
curl -X POST http://127.0.0.1:8000/api/v1/saved-estimates -H "Authorization: Bearer user-a-token" \
  -H "Content-Type: application/json" \
  -d '{"city":"London","propertyType":"Entire rental unit","roomType":"Entire home/apt","accommodates":4,"bedrooms":2,"beds":2,"bathrooms":1}'
```

### 4.9 `GET /api/v1/options` — form options
- **Auth:** none (contains no user data).
- **Success `200`:** `data` = `{ propertyTypes[], roomTypes[], amenities[{value,label}], seasons[], cities[], currency }`
  (dataset values).
  The frontend builds its select boxes and amenity chips from this, so they always match the server's validation rules.

### 4.10 `GET /api/v1/health` — health check (monitoring)
- **Auth:** none. Used by the watchdog (`python -m scripts.watchdog`), which alerts the team on Telegram when the
  backend is down (README, section 10). It can also be used by a hosting platform's health check.
- Checks that the API answers and that the database answers a test query (`SELECT 1`).
- **`200`** when both work:
  ```json
  { "success": true, "message": "SmartHost is healthy.", "data": { "status": "ok", "database": "ok" } }
  ```
- **`503 SERVICE_UNAVAILABLE`** when the database check fails; `details` names the part that failed:
  ```json
  { "success": false, "error": { "code": "SERVICE_UNAVAILABLE",
    "message": "SmartHost is not healthy: the database check failed.",
    "details": [ { "field": "database", "message": "The database did not answer a test query (SELECT 1)." } ] } }
  ```
  A failed database check also sends the "Cannot connect to the database" Telegram alert.
- If the API itself is down, there is no answer at all: the watchdog counts that as a failed check too.

```bash
curl http://127.0.0.1:8000/api/v1/health
```

---

## 5. Status-code coverage

| Status | Example request that triggers it |
|---:|---|
| 200 | `GET /apartments` as user A |
| 201 | `POST /apartments` with a valid body |
| 400 | `POST /apartments` with `{}` or with broken JSON; `GET /apartments?page=0` |
| 401 | any `/apartments` call with no token or `Bearer wrong` |
| 403 | `GET /apartments?ownerId=user-b` as host A; `POST`/`PUT`/`DELETE /apartments…` or `POST /estimates` with `guest-token` |
| 201 | `POST /auth/register` with a new email |
| 401 | `POST /auth/login` with a wrong password |
| 404 | `GET /apartments/apt_999`; user A → `GET /apartments/apt_201` |
| 405 | `PATCH /apartments/apt_101`; `DELETE /apartments` |
| 409 | `POST` a title user A already has ("Cosy studio by the Thames") |
| 200 | `POST /estimates` with valid features; `GET /apartments/apt_101/estimate` as user A |
| 400 | `POST /estimates` with `{"season":"winter"}`; `GET /apartments/apt_101/estimate?foo=1` |
| 404 | user A → `GET /apartments/apt_201/estimate` |
| 201 | `POST /saved-estimates` with valid features as user A |
| 404 | user A → `GET /saved-estimates/{id of user B's estimate}` |
| 200 | `GET /health` while the API and the database work |
| 503 | `GET /health` when the database cannot be opened |

## 6. Mock data

| id | owner | title | city |
|---|---|---|---|
| `apt_101` | user-a | Sunny flat near Vondelpark | Amsterdam |
| `apt_102` | user-a | Cosy studio by the Thames | London |
| `apt_103` | user-a | Loft in the Gothic Quarter | Barcelona |
| `apt_201` | user-b | Family house in Lisbon | Lisbon |
| `apt_202` | user-b | Modern apartment in Berlin Mitte | Berlin |
| `apt_301` | admin | Demo listing owned by admin | Paris |

All demo apartments are in Kaggle dataset cities, so their estimates work. Databases created before this change
(demo apartments in Baku, Gabala, Sheki and Ganja) are updated automatically at startup; demo apartments that
a user has already edited are left unchanged.

`apt_999` does not exist — use it to demonstrate `404`. New ids start at `apt_1001`.
