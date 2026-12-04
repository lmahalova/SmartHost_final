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
- Account registration and email/password login for hosts and users (bearer session tokens; the Assignment 2
  predefined tokens still work for the demo accounts).
- Role-based authorization for regular users and administrators.
- Input validation for apartment data and query parameters.
- Apartment filtering and pagination.
- Standardized JSON success and error responses.
- In-memory storage with six predefined apartments.
- Responsive HTML greeting page containing project information, contributors, API endpoints, and status.
- Interactive API documentation through FastAPI Swagger UI.
- Telegram error alerts: every unexpected server error (500) sends a short message to the developers' Telegram chat
  (off unless configured; see section 15).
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
- **Telegram Bot API** — Error alerts for developers (called with Python's standard library, no extra package).

## 4. Project Structure

```text
SmartHost_final/
├── app/
│   ├── __init__.py
│   ├── accounts.py        # registration, login, password hashing, sessions
│   ├── alerts.py          # Telegram alerts for unexpected server errors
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
│   │   ├── components/    # AuthPage, ApartmentList, ApartmentForm, PriceDialog, Estimator, EstimateResult, FeatureFields, fields
│   │   ├── auth.css       # login / registration and user view styles
│   │   ├── api.js         # REST client for the backend
│   │   ├── App.jsx
│   │   └── styles.css
│   ├── index.html
│   ├── package.json
│   └── vite.config.js
├── tests/
│   ├── conftest.py        # switches Telegram alerts off for every test
│   ├── test_alerts.py
│   ├── test_apartments.py
│   ├── test_auth.py
│   └── test_estimates.py
├── docs/
│   ├── API.md
├── postman/
│   └── SmartHost.postman_collection.json
├── .env.example           # Telegram alert settings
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

The app opens on a **log in / create account** page. Register as a **host** or a **user**, or use one of the demo
accounts listed there (password `demo1234`). What you see depends on the role:

- **Hosts** get **My apartments** (list, filter, add, edit and delete their own apartments, with form validation that
  shows the server's field errors) and the **Price estimator**. Other hosts' apartments are not visible.
- **Users** get **Browse apartments**: every listed apartment, read-only. **View price** shows the listed price next to
  the estimated fair price, with the explanation and similar listings.
- **Administrators** see and manage every apartment.

Pages for hosts:

- **Price estimator**: shows the estimated nightly price, the fair range, why the price is what it is and similar
  listings. Every change in the form updates the estimate (what-if analysis). When an apartment is opened
  from its card, the page shows how much each change would add or remove, and the estimate can be saved as the
  apartment's price with one click.

### Step 7 — Run the tests

```bash
python -m pytest
```

## 6. Authentication and Authorization

Users register (`POST /api/v1/auth/register`) or log in (`POST /api/v1/auth/login`) with email and password and
receive a bearer token. Include it in the Authorization header:

```http
Authorization: Bearer <token>
```

| Role | Permissions |
|---|---|
| `host` | Create, view, update and delete **their own** apartments; price estimator |
| `user` | View **all** apartments, their prices and estimated prices; cannot create, update or delete (`403`) |
| `admin` | View and manage all apartments (cannot be registered) |

Demo accounts (password `demo1234`); their predefined tokens from Assignment 2 still work without logging in:

| Account | Email | Role | Predefined token |
|---|---|---|---|
| Host A | `host.a@smarthost.test` | host | `user-a-token` |
| Host B | `host.b@smarthost.test` | host | `user-b-token` |
| Demo Guest | `guest@smarthost.test` | user | `guest-token` |
| Administrator | `admin@smarthost.test` | admin | `admin-token` |

Hosts cannot access, modify, or delete apartments belonging to other hosts: those requests return `404 Not Found`
to avoid revealing the existence of inaccessible resources.

Passwords are stored only as salted PBKDF2-SHA256 hashes. Accounts and sessions are kept in memory like the
apartments, so registered accounts and logins are reset when the server restarts.

## 7. API Endpoints

All apartment endpoints require bearer-token authentication.

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/v1/greeting` | Display the public HTML greeting page |
| POST | `/api/v1/auth/register` | Create a host or user account (returns a token) |
| POST | `/api/v1/auth/login` | Log in with email and password (returns a token) |
| GET | `/api/v1/auth/me` | The logged-in account |
| POST | `/api/v1/auth/logout` | End the current session |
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
| Isgandar Jafarli | Standardized responses, error handling, greeting page, documentation, and Telegram error alerts |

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

- Accounts and login sessions are stored in memory and reset when the server restarts (no database yet).
- Apartment records are stored in memory.
- No external database is connected.
- Price estimates come from a transparent baseline estimator (comparable listings plus per-feature adjustments) over
  42 dataset-style reference listings in `app/market_data.py`. It will be replaced by the ML model trained on the
  Kaggle dataset; the estimate response already contains `modelInput`, the listing keyed by dataset column name.
- The allowed `property_type` and `amenities` values are the standard Inside Airbnb values. They should be checked
  against `airbnb_train.csv` once it is downloaded, and the dataset's cities should be compared with the cities
  SmartHost users enter.
- The plain-language explanation is generated from a template. The LLM-based AI explanation is planned for future development.
- Telegram alerts cover errors the backend can catch. Errors inside the React frontend, and the whole server being
  down (a crashed server cannot send its own alert), are not reported yet.

## 14. Demonstration

The project demonstration video will show the greeting page, successful CRUD operations, authentication and authorization failures, and input validation errors.

## 15. Telegram Error Alerts

When the backend hits an unexpected error (HTTP `500`), it sends a short message to the developers' Telegram chat, so a
problem on the website is noticed without anyone watching the server log. The code is in `app/alerts.py`; it is called
from the `500` handler in `app/main.py`.

Example message:

```text
🚨 SmartHost: server error (production)
GET /api/v1/apartments → 500
RuntimeError: database is locked
at app/main.py:149 in list_apartments
Request ID: 900fac60de7b
Time: 2026-12-04 17:48:19 UTC
```

The response the client receives is unchanged (the generic `INTERNAL_ERROR` envelope), plus an `X-Request-ID` header with
the same ID, so a user's bug report can be matched to the alert.

- **What is sent:** the HTTP method, the route template (`/api/v1/apartments/{apt_id}`, not the real ID), the error type,
  the error message (cut to 300 characters), the file and line in `app/`, the request ID and the time.
- **What is never sent:** request bodies, query strings, headers (so no tokens or passwords) and account data.
- **No flooding:** the same error (same type, endpoint and code line) is reported at most once every 10 minutes
  (`ALERT_COOLDOWN_SECONDS`). The next alert for it says how many times it happened in between.
- **Never breaks the website:** the message is sent after the response has gone out. If Telegram is slow or
  unreachable, the failure is only logged, and the bot token is never written to the log.

### Setup

1. In Telegram, open **BotFather**, send `/newbot` and follow the steps. Copy the bot token it gives you.
2. Open a chat with your new bot and press **Start** (or add the bot to the team's group and send `/start@YourBotName`).
3. Open `https://api.telegram.org/bot<TOKEN>/getUpdates` in a browser and copy `chat.id` from the result (group IDs
   start with `-`).
4. Set the variables (see `.env.example`) in the terminal that runs the server:

   ```bash
   export TELEGRAM_BOT_TOKEN="123456:ABC..."
   export TELEGRAM_CHAT_ID="-1001234567890"
   export SMARTHOST_ENV="local"     # shown in the message title
   ```

   On Windows PowerShell: `$env:TELEGRAM_BOT_TOKEN="123456:ABC..."`, and the same for the others.
5. Check the setup: `python -m app.alerts --test` sends a test message.

Without `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID`, alerts are off. The tests never send messages
(`tests/conftest.py` switches alerts off for every test). Never commit the token: `.env` is in `.gitignore`.

### Tests

`tests/test_alerts.py` has 15 tests with a fake Telegram: one alert per server error with the right content; no IDs,
tokens or query strings in the message; no alerts for `4xx` errors; the `500` response unchanged, with `X-Request-ID`;
a Telegram failure never breaks the API; repeats are suppressed and counted; a failed send is retried next time; message
limits; and the `--test` command.
