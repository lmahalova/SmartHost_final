# SmartHost — Mock Backend REST API

**Course:** CSCI 3509 — Software Engineering  
**Assignment:** Assignment 2  
**Project:** SmartHost  
**Repository:** https://github.com/lmahalova/SmartHost_final

## 1. Project Overview

SmartHost is a platform designed to help owners of short-term rental properties manage their apartments and make informed rental pricing decisions.

The long-term project aims to incorporate machine learning for nightly price estimation and an AI assistant to explain pricing recommendations.

For Assignment 2, we developed a **mock backend REST API** that allows users to manage apartment listings.

The prototype uses in-memory data and predefined authentication tokens. It does not require an external database or a real authentication service.

## 2. Implemented Features

- REST API supporting apartment CRUD operations.
- Mock bearer-token authentication.
- Role-based authorization for regular users and administrators.
- Input validation for apartment data and query parameters.
- Apartment filtering and pagination.
- Standardized JSON success and error responses.
- In-memory storage with six predefined apartments.
- Responsive HTML greeting page containing project information, contributors, API endpoints, and status.
- Interactive API documentation through FastAPI Swagger UI.
- Listing features aligned with the Kaggle
  [Airbnb Rental Price Prediction](https://www.kaggle.com/competitions/rental-price-predict/data) dataset
  (`property_type`, `room_type`, `accommodates`, `bedrooms`, `beds`, `bathrooms`, `amenities`,
  `host_is_superhost`, `number_of_reviews`, `review_scores_rating`, `latitude`, `longitude`), so the
  trained price model can use exactly what hosts enter. See `app/dataset_schema.py` and section 3 of `docs/API.md`.

## 3. Technologies Used

- **Python** — Backend programming language.
- **FastAPI** — REST API framework.
- **Uvicorn** — ASGI application server.
- **Pydantic** — Supporting data validation framework dependency.
- **HTML/CSS** — Greeting page.
- **Git and GitHub** — Version control and team collaboration.
- **Postman** — Manual API testing.

## 4. Project Structure

```text
SmartHost_final/
├── app/
│   ├── __init__.py
│   ├── auth.py
│   ├── config.py
│   ├── dataset_schema.py  # listing features = Kaggle dataset columns
│   ├── errors.py
│   ├── greeting.py
│   ├── main.py
│   ├── market_data.py     # reference listings used for comparables
│   ├── pricing.py         # baseline price estimator
│   ├── responses.py
│   ├── service.py
│   ├── store.py
│   └── validation.py
├── frontend/              # React + Vite user interface
│   ├── src/
│   │   ├── components/    # ApartmentList, ApartmentForm, Estimator, EstimateResult, FeatureFields, fields
│   │   ├── api.js         # REST client for the backend
│   │   ├── App.jsx
│   │   └── styles.css
│   ├── index.html
│   ├── package.json
│   └── vite.config.js
├── tests/
│   ├── test_apartments.py
│   └── test_estimates.py
├── docs/
│   ├── API.md
├── postman/
│   └── SmartHost.postman_collection.json
├── .gitignore
├── CONTRIBUTORS.md
├── README.md
└── requirements.txt
```

The documentation and Postman files are included in the structure for the final submission and must be added to the repository.

## 5. Installation and Setup

### Prerequisites

- Python 3.10 or newer
- Git
- pip

### Step 1 — Clone the repository

```bash
git clone https://github.com/lmahalova/SmartHost_final.git
cd SmartHost_final
```

The repository is private, so cloning requires authorized GitHub access.

### Step 2 — Create a virtual environment

```bash
python3 -m venv .venv
```

Activate it on macOS/Linux:

```bash
source .venv/bin/activate
```

On Windows:

```bash
.venv\Scripts\activate
```

### Step 3 — Install dependencies

```bash
python -m pip install -r requirements.txt
```

### Step 4 — Run the API

```bash
python -m uvicorn app.main:app --reload
```

The API will be available at:

http://127.0.0.1:8000

### Step 5 — Open the documentation

- Greeting page: http://127.0.0.1:8000/api/v1/greeting
- Swagger UI: http://127.0.0.1:8000/docs
- OpenAPI specification: http://127.0.0.1:8000/openapi.json

### Step 6 — Run the frontend

Requires Node.js 18 or newer. Keep the backend running and, in a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. The Vite dev server forwards every `/api` request to the backend on
`http://127.0.0.1:8000`. If your backend uses another address, set `SMARTHOST_API_URL`
(for example `SMARTHOST_API_URL=http://127.0.0.1:8001 npm run dev`).

The interface has two pages:

- **Apartments**: list, filter, add, edit and delete apartments, with form validation that shows the server's field errors.
  Switch between the mock users (User A, User B, Administrator) in the top-right corner.
- **Price estimator**: shows the estimated nightly price, the fair range, why the price is what it is, similar listings and
  amenity suggestions. Every change in the form updates the estimate (what-if analysis). When an apartment is opened
  from its card, the page shows how much each change would add or remove, and the estimate can be saved as the
  apartment's price with one click.

### Step 7 — Run the tests

```bash
python -m pytest
```

## 6. Authentication and Authorization

The API uses predefined bearer tokens instead of real user accounts.

| User | Bearer Token | Permissions |
|---|---|---|
| User A | `user-a-token` | Manage their own apartments |
| User B | `user-b-token` | Manage their own apartments |
| Administrator | `admin-token` | Manage all apartments |

Include the token in the Authorization header:

```http
Authorization: Bearer user-a-token
```

Regular users cannot access, modify, or delete apartments belonging to other users.

Administrators can view and manage apartments belonging to any user.

For individual apartment requests, attempts to access another user's apartment return `404 Not Found` to avoid revealing the existence of inaccessible resources.

## 7. API Endpoints

All apartment endpoints require bearer-token authentication.

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/v1/greeting` | Display the public HTML greeting page |
| GET | `/api/v1/apartments` | List accessible apartments |
| GET | `/api/v1/apartments/{apt_id}` | Retrieve an apartment by ID |
| POST | `/api/v1/apartments` | Create a new apartment |
| PUT | `/api/v1/apartments/{apt_id}` | Replace an existing apartment |
| DELETE | `/api/v1/apartments/{apt_id}` | Delete an apartment |
| GET | `/api/v1/apartments/{apt_id}/estimate` | Estimate the nightly price of a saved apartment (`?season=low\|mid\|high`) |
| POST | `/api/v1/estimates` | Estimate a nightly price from apartment details (used for what-if analysis) |
| GET | `/api/v1/options` | Public form options: property types, room types, amenities, seasons, cities |

The apartment listing endpoint supports pagination and filters including `page`, `perPage`, `city`, `propertyType`, `roomType`, `minAccommodates`, and `ownerId`.

## 8. Example API Requests

### Retrieve apartments

```bash
curl -H "Authorization: Bearer user-a-token" \
http://127.0.0.1:8000/api/v1/apartments
```

User A receives only their own apartment records.

### Retrieve a specific apartment

```bash
curl -H "Authorization: Bearer user-a-token" \
http://127.0.0.1:8000/api/v1/apartments/apt_101
```

### Create an apartment

```bash
curl -X POST http://127.0.0.1:8000/api/v1/apartments \
-H "Authorization: Bearer user-a-token" \
-H "Content-Type: application/json" \
-d '{
  "title": "Modern Apartment in Baku",
  "city": "Baku",
  "propertyType": "Entire rental unit",
  "roomType": "Entire home/apt",
  "accommodates": 4,
  "bedrooms": 2,
  "beds": 2,
  "bathrooms": 1,
  "amenities": ["Wifi", "Kitchen"],
  "hostIsSuperhost": false,
  "description": "Comfortable apartment in the city center.",
  "nightlyPrice": 85
}'
```

A successful creation returns HTTP `201 Created`.

### Test authentication failure

```bash
curl http://127.0.0.1:8000/api/v1/apartments
```

Without an Authorization header, the API returns HTTP `401 Unauthorized`.

### Test ownership restrictions

```bash
curl -H "Authorization: Bearer user-a-token" \
http://127.0.0.1:8000/api/v1/apartments/apt_201
```

Apartment `apt_201` belongs to User B, so User A receives HTTP `404 Not Found`.

## 9. Standardized Responses

Successful API requests return a consistent JSON response structure.

Example:

```json
{
  "success": true,
  "message": "Apartment retrieved successfully.",
  "data": {
    "id": "apt_101",
    "ownerId": "user-a",
    "title": "Sunny flat near Fountain Square"
  }
}
```

The example above shows selected apartment fields for readability.

Errors follow this structure:

```json
{
  "success": false,
  "error": {
    "code": "NOT_FOUND",
    "message": "Apartment 'apt_999' was not found."
  }
}
```

Supported error statuses include:

| HTTP Status | Description |
|---|---|
| 400 | Invalid request or validation failure |
| 401 | Missing or invalid authentication |
| 403 | Forbidden operation |
| 404 | Resource or endpoint not found |
| 405 | HTTP method not allowed |
| 409 | Conflicting apartment data |
| 500 | Unexpected server error |

## 10. Mock Data

The API starts with six predefined apartments:

- Three apartments belonging to User A.
- Two apartments belonging to User B.
- One apartment belonging to the administrator.

All records are stored in memory. Changes made through POST, PUT, and DELETE are temporary and reset when the application starts with a fresh in-memory store.

No external database is required.

## 11. Manual Testing

The API can be tested using Swagger UI, Postman, or curl.

The main test scenarios include:

- Successfully creating, retrieving, updating, and deleting apartments.
- Retrieving apartment lists with filters and pagination.
- Verifying that User A and User B only access their own apartments.
- Verifying administrator access.
- Testing missing and invalid bearer tokens.
- Testing malformed JSON and invalid apartment data.
- Testing nonexistent apartments and duplicate-title conflicts.
- Accessing the public HTML greeting page.

A Postman collection is provided in `postman/SmartHost.postman_collection.json`.

## 12. Team Contributions

| Team Member | Responsibilities |
|---|---|
| Leyla Mahalova | Project setup, mock apartment storage, CRUD business logic, and API integration |
| Gunel Zeynalzada | Mock authentication and input validation |
| Isgandar Jafarli | Standardized responses, error handling, greeting page, and documentation |

For student IDs and additional contribution information, see [CONTRIBUTORS.md](CONTRIBUTORS.md).

### Git Collaboration

Development was organized into feature branches, with changes submitted through GitHub pull requests and merged into `main`.

To inspect the actual commit authors and their contributions:

```bash
git shortlog -sn --all
```

To inspect the development history:

```bash
git log --oneline --all
```

## 13. Project Limitations

This is an educational prototype developed for Assignment 2.

- Authentication is simulated using predefined tokens.
- Apartment records are stored in memory.
- No external database is connected.
- Price estimates come from a transparent baseline estimator (comparable listings plus per-feature adjustments) over
  42 dataset-style reference listings in `app/market_data.py`. It will be replaced by the ML model trained on the
  Kaggle dataset; the estimate response already contains `modelInput`, the listing keyed by dataset column name.
- The allowed `property_type` and `amenities` values are the standard Inside Airbnb values. They should be checked
  against `airbnb_train.csv` once it is downloaded, and the dataset's cities should be compared with the cities
  SmartHost users enter.
- The plain-language explanation is generated from a template. The LLM-based AI explanation is planned for future development.

## 14. Demonstration

The project demonstration video will show the greeting page, successful CRUD operations, authentication and authorization failures, and input validation errors.

