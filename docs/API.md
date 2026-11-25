# SmartHost API Documentation (v1)

Base URL (local): `http://127.0.0.1:8000`  ·  Swagger UI: `/docs`

**Main resource:** `apartments` — an apartment a host wants to price.
All JSON responses use the envelope described below. Mock data lives in memory and resets on restart.

## 1. Authentication & authorization

Send one of the predefined tokens on every `/apartments` request:

```http
Authorization: Bearer user-a-token
```

| Role | Token | `ownerId` | Permissions |
|---|---|---|---|
| Regular user A | `user-a-token` | `user-a` | Manages only own apartments |
| Regular user B | `user-b-token` | `user-b` | Manages only own apartments |
| Administrator | `admin-token` | `admin` | Reads, updates, deletes **all** apartments |

`GET /api/v1/greeting` is public (so it opens in a browser).

**Design decision — 404 instead of 403 for other users' apartments.** When a regular user requests, updates or
deletes an apartment owned by someone else, the API returns `404 Not Found` with the same message as for an id that
does not exist. This avoids leaking which ids exist. `403 Forbidden` is used only when a regular user explicitly
requests another owner's data through the admin-only `ownerId` list filter.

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
`details` appears only for `VALIDATION_ERROR`. Errors never contain stack traces, paths or internal details.

### Error codes

| Code | HTTP | When |
|---|---:|---|
| `VALIDATION_ERROR` | 400 | Missing/invalid/unknown field, bad query parameter |
| `INVALID_JSON` | 400 | Body empty, not valid JSON, or not a JSON object |
| `UNAUTHORIZED` | 401 | Token missing, malformed header, or invalid token (response has `WWW-Authenticate: Bearer`) |
| `FORBIDDEN` | 403 | Regular user uses `ownerId` filter for another user |
| `NOT_FOUND` | 404 | Unknown id, apartment owned by someone else (regular users), or unknown route |
| `METHOD_NOT_ALLOWED` | 405 | e.g. `PATCH /apartments/{id}`, `DELETE /apartments` (response has `Allow` header) |
| `CONFLICT` | 409 | Same owner already has an apartment with this title (case-insensitive) |
| `INTERNAL_ERROR` | 500 | Unexpected failure (generic message only) |

**Order of checks:** 401 → 404 (id/ownership) → 400 (body) → 409.

## 3. The apartment object

| Field | Type | Rules | Notes |
|---|---|---|---|
| `id` | string | read-only | e.g. `apt_101` |
| `ownerId` | string | read-only | set from the token on create; never changes |
| `title` | string | **required**, 3–100 chars (trimmed) | unique per owner (case-insensitive) |
| `city` | string | **required**, 2–60 chars | |
| `propertyType` | string | **required**, one of `apartment`, `studio`, `house`, `loft` | |
| `guests` | integer | **required**, 1–16 | |
| `bedrooms` | integer | **required**, 0–10 | |
| `bathrooms` | integer | **required**, 1–10 | |
| `amenities` | string[] | optional, default `[]`; allowed: `wifi`, `kitchen`, `parking`, `air_conditioning`, `balcony`, `washer`, `tv`, `pool`, `elevator`, `sea_view` | duplicates removed |
| `description` | string \| null | optional, ≤ 500 chars | |
| `nightlyPrice` | number \| null | optional, 1–10000 (USD) | owner's current price |
| `createdAt`, `updatedAt` | string | read-only, ISO-8601 UTC | |

Sending `id`, `ownerId`, `createdAt`, `updatedAt` or any unknown field → `400 VALIDATION_ERROR`.
Booleans are not accepted as integers; numbers sent as strings are rejected.

---

## 4. Endpoints

### 4.1 `GET /api/v1/greeting` — HTML welcome page
- **Auth:** none. **Response:** `200`, `Content-Type: text/html; charset=utf-8`.
- Shows project info, team (name, student ID, contribution), every endpoint, and API status/version.

### 4.2 `GET /api/v1/apartments` — list
- **Headers:** `Authorization: Bearer <token>` (any role). Regular users get only their own; admin gets all.
- **Query parameters** (all optional; unknown ones are rejected):

| Param | Type | Default | Rule |
|---|---|---|---|
| `page` | int | 1 | ≥ 1 |
| `perPage` | int | 10 | 1–50 |
| `city` | string | – | case-insensitive exact match |
| `propertyType` | string | – | one of the allowed types |
| `minGuests` | int | – | 1–16; `guests >= minGuests` |
| `ownerId` | string | – | admin: any owner. Regular user: only their own id, otherwise `403` |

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
    { "id": "apt_101", "ownerId": "user-a", "title": "Sunny flat near Fountain Square", "city": "Baku",
      "propertyType": "apartment", "guests": 4, "bedrooms": 2, "bathrooms": 1,
      "amenities": ["wifi", "kitchen", "air_conditioning"],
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
  -d '{"title":"Balcony studio","city":"Baku","propertyType":"studio","guests":2,"bedrooms":0,"bathrooms":1,"amenities":["wifi","balcony"],"nightlyPrice":52.5}'
```
```json
{
  "success": true,
  "message": "Apartment created successfully.",
  "data": { "id": "apt_1001", "ownerId": "user-a", "title": "Balcony studio", "city": "Baku",
            "propertyType": "studio", "guests": 2, "bedrooms": 0, "bathrooms": 1,
            "amenities": ["wifi", "balcony"], "description": null, "nightlyPrice": 52.5,
            "createdAt": "2026-11-19T11:19:52Z", "updatedAt": "2026-11-19T11:19:52Z" }
}
```
Validation failure example (`400`), body `{"title":"ab","guests":"2","color":"red"}`:
```json
{
  "success": false,
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "The request contains invalid or missing fields.",
    "details": [
      { "field": "color", "message": "Unknown field. Allowed fields: title, city, propertyType, guests, bedrooms, bathrooms, amenities, description, nightlyPrice." },
      { "field": "title", "message": "Title is required and must contain at least 3 characters." },
      { "field": "city", "message": "City is required and must contain at least 2 characters." },
      { "field": "propertyType", "message": "Property type is required and must be one of: apartment, studio, house, loft." },
      { "field": "guests", "message": "Guests must be an integer." },
      { "field": "bedrooms", "message": "Bedrooms is required and must be an integer between 0 and 10." },
      { "field": "bathrooms", "message": "Bathrooms is required and must be an integer between 1 and 10." }
    ]
  }
}
```

### 4.5 `PUT /api/v1/apartments/{id}` — replace
- **Headers:** `Authorization: Bearer <token>`, `Content-Type: application/json`. **Path:** `id`. **Body:** full apartment (same rules as POST).
- `PUT` **replaces** the apartment: optional fields not sent (`amenities`, `description`, `nightlyPrice`) are reset to their defaults.
  `id`, `ownerId`, `createdAt` are preserved (admin editing a user's apartment does not change its owner).
- **Success `200`** — updated apartment.
- **Errors:** `401`; `404 NOT_FOUND`; `400 INVALID_JSON`; `400 VALIDATION_ERROR`; `409 CONFLICT` (title already used by the same owner on another apartment).

```bash
curl -X PUT http://127.0.0.1:8000/api/v1/apartments/apt_101 \
  -H "Authorization: Bearer user-a-token" -H "Content-Type: application/json" \
  -d '{"title":"Sunny flat (renovated)","city":"Baku","propertyType":"apartment","guests":4,"bedrooms":2,"bathrooms":1,"nightlyPrice":72}'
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

- **Headers:** `Authorization: Bearer <token>` (any role), `Content-Type: application/json`.
- **Body:**

| Field | Type | Rules |
|---|---|---|
| `city`, `propertyType`, `guests`, `bedrooms`, `bathrooms` | | **required**, same rules as the apartment object |
| `amenities` | string[] | optional, same allowed values as the apartment object |
| `season` | string | optional, `low` \| `mid` \| `high` (default `mid`) |
| `nightlyPrice` | number \| null | optional, 1–10000. If sent, the response says whether it is fair. |

- **Success `200`** — the estimate object:

| Field | Meaning |
|---|---|
| `estimatedPrice`, `currency` | Fair nightly price (rounded, USD) |
| `priceRange` | `{min, max}`, the fair price range |
| `confidence` | `high` / `medium` / `low` (`low` = no market data for this city) |
| `factors[]` | `{feature, label, impact}`, how much each feature adds (+) or removes (−), in USD |
| `comparables[]` | the 5 most similar market listings with a `similarity` score (0–100) |
| `suggestions[]` | up to 3 missing amenities with the biggest `estimatedIncrease` |
| `summary` | plain-language explanation (placeholder until the LLM explanation is added) |
| `currentPrice`, `priceStatus` | the sent `nightlyPrice` and `underpriced` / `fair` / `overpriced` (or `null`) |
| `model` | name of the estimator in use (`baseline-comparables-v1`) |
| `input` | the features that were used |

- **Errors:** `401 UNAUTHORIZED`; `400 INVALID_JSON`; `400 VALIDATION_ERROR` (with `details`).

```bash
curl -X POST http://127.0.0.1:8000/api/v1/estimates \
  -H "Authorization: Bearer user-a-token" -H "Content-Type: application/json" \
  -d '{"city":"Baku","propertyType":"apartment","guests":4,"bedrooms":2,"bathrooms":1,"amenities":["wifi","kitchen"],"nightlyPrice":65}'
```
```json
{
  "success": true,
  "message": "Price estimated successfully.",
  "data": {
    "estimatedPrice": 66.0, "currency": "USD", "priceRange": { "min": 59.0, "max": 73.0 },
    "season": "mid", "confidence": "high",
    "factors": [ { "feature": "city", "label": "Location (Baku)", "impact": 40.0 },
                 { "feature": "bedrooms", "label": "2 bedroom(s)", "impact": 24.0 }, "…" ],
    "comparables": [ { "id": "mkt_008", "title": "Central apartment in Baku", "nightlyPrice": 98.0, "similarity": 71, "…": "…" } ],
    "suggestions": [ { "amenity": "pool", "label": "Pool", "estimatedIncrease": 22.0 }, "…" ],
    "summary": "An apartment in Baku for 4 guest(s) is estimated at about $66 per night, …",
    "currentPrice": 65.0, "priceStatus": "fair",
    "model": { "name": "baseline-comparables-v1", "note": "…" },
    "input": { "city": "Baku", "propertyType": "apartment", "guests": 4, "bedrooms": 2, "bathrooms": 1, "amenities": ["wifi", "kitchen"] }
  }
}
```

**How the baseline estimator works** (`app/pricing.py`). This stands in until the ML model trained on the Kaggle
dataset is ready. An additive model gives each feature a value, and those values are the `factors`. The 5 most
similar reference listings (`app/market_data.py`) are selected. Each one's price is adjusted for its feature
differences from the requested apartment, and the adjusted prices are averaged, weighted by similarity. Finally a
season multiplier is applied (low ×0.85, high ×1.2). The range width comes from how much the comparables disagree,
between ±10% and ±35%.

### 4.8 `GET /api/v1/apartments/{id}/estimate` — estimate a saved apartment
- **Headers:** `Authorization: Bearer <token>`. **Path:** `id`. **Query:** optional `season` (`low` | `mid` | `high`).
- Same ownership rules as `GET /apartments/{id}`: a regular user gets `404` for another user's apartment.
- **Success `200`** — the estimate object (4.7) plus `apartmentId`. `currentPrice` / `priceStatus` compare the
  apartment's saved `nightlyPrice` with the estimate.
- **Errors:** `401`; `404 NOT_FOUND`; `400 VALIDATION_ERROR` (unknown query parameter or invalid `season`).

```bash
curl "http://127.0.0.1:8000/api/v1/apartments/apt_101/estimate?season=high" -H "Authorization: Bearer user-a-token"
```

### 4.9 `GET /api/v1/options` — form options
- **Auth:** none (contains no user data).
- **Success `200`:** `data` = `{ propertyTypes[], amenities[{value,label}], seasons[], cities[], currency }`.
  The frontend builds its select boxes and amenity chips from this, so they always match the server's validation rules.

---

## 5. Status-code coverage

| Status | Example request that triggers it |
|---:|---|
| 200 | `GET /apartments` as user A |
| 201 | `POST /apartments` with a valid body |
| 400 | `POST /apartments` with `{}` or with broken JSON; `GET /apartments?page=0` |
| 401 | any `/apartments` call with no token or `Bearer wrong` |
| 403 | `GET /apartments?ownerId=user-b` as user A |
| 404 | `GET /apartments/apt_999`; user A → `GET /apartments/apt_201` |
| 405 | `PATCH /apartments/apt_101`; `DELETE /apartments` |
| 409 | `POST` a title user A already has ("Cosy studio by the Boulevard") |
| 200 | `POST /estimates` with valid features; `GET /apartments/apt_101/estimate` as user A |
| 400 | `POST /estimates` with `{"season":"winter"}`; `GET /apartments/apt_101/estimate?foo=1` |
| 404 | user A → `GET /apartments/apt_201/estimate` |

## 6. Mock data

| id | owner | title | city |
|---|---|---|---|
| `apt_101` | user-a | Sunny flat near Fountain Square | Baku |
| `apt_102` | user-a | Cosy studio by the Boulevard | Baku |
| `apt_103` | user-a | Mountain loft in Gabala | Gabala |
| `apt_201` | user-b | Family house in Sheki | Sheki |
| `apt_202` | user-b | Modern apartment in Ganja | Ganja |
| `apt_301` | admin | Demo listing owned by admin | Baku |

`apt_999` does not exist — use it to demonstrate `404`. New ids start at `apt_1001`.
