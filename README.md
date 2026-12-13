# SmartHost — Fair Nightly Prices for Short-Term Rentals


## 1. Project Overview

SmartHost helps owners of Airbnb-style apartments choose a fair nightly price. The host describes the apartment
(city, property and room type, guests, bedrooms, beds, bathrooms, amenities) and a LightGBM model trained on the
Kaggle Airbnb dataset estimates the nightly price, with a price range, the details that raise or lower it, the most
similar real listings and the amenities that would earn more. Every change in the form updates the estimate.

React frontend, FastAPI backend, REST API, SQLite database, and self-monitoring with Telegram alerts.

**Roles:** hosts manage and price their own apartments; users (guests) browse all apartments and compare each listed
price with its fair price; administrators manage everything.

## 2. Features

| Requirement | Feature |
|---|---|
| FR-01 | Registration, login and logout for hosts and users (bearer session tokens) |
| FR-02 | Apartment form with validation on the client and the server; CRUD with filters and pagination |
| FR-03 | Nightly price estimate from the trained LightGBM model, with a price range and confidence |
| FR-04 | The 5 most similar real listings in the same city, each with a 0–100% match score |
| FR-05 | "Why this price?": the factors that raise or lower the price, and a short explanation written by Google Gemini from the model's numbers (a template summary when no Gemini key is set) |
| FR-06 | What-if analysis: every change in the estimator updates the price |
| FR-07 | "How to earn more": the amenities that would raise the price most |
| FR-08 | Documented REST API: Swagger UI at `/docs`, `docs/API.md`, Postman collection |
| FR-09 | Monitoring and Telegram alerts (section 10) |

The app works right after cloning: the trained model is in `models/`, and a built-in sample of 6,340 real Kaggle
listings (`data/sample/`) is loaded on the first start for similar listings. Data source:
[Kaggle — Airbnb Rental Price Prediction](https://www.kaggle.com/competitions/rental-price-predict/data).

**Supported cities:** estimates work only for the 108 cities in the dataset (for example London, Amsterdam, Paris,
Barcelona). Other cities, such as Baku, return `400` "No Kaggle market data for this location"; apartments in them can
still be saved. The full list is in `GET /api/v1/options` and in the estimator's city field. Prices are in the
dataset's own units, labelled with the city's likely currency and never converted.

## 3. Technologies

Python, FastAPI, Uvicorn · SQLite · LightGBM, pandas · React 18, Vite, plain CSS · pytest · GitHub Actions (CI) ·
Postman · Telegram Bot API.

## 4. Project Structure

```text
SmartHost_final/
├── app/            # FastAPI backend: routes, auth, validation, SQLite storage, pricing, AI explanation, monitoring, alerts
├── ml/             # model training and prediction
├── models/         # trained LightGBM models
├── data/sample/    # built-in sample of Kaggle listings
├── frontend/       # React + Vite user interface
├── scripts/        # dataset import, market sample, watchdog
├── tests/          # pytest suite
├── docs/           # API reference, diagrams, software engineering notes
├── postman/        # Postman collection
├── .github/        # CI workflow
├── .env.example    # Gemini, Telegram and monitoring settings
├── CONTRIBUTORS.md # Assignment 2 team members and responsibilities
└── requirements.txt
```

## 5. Setup

Works on Windows, macOS and Linux. You need **Python 3.10+**, **Node.js 18+** and **Git**.
**macOS only:** run `brew install libomp` once (LightGBM needs it). On macOS/Linux use `python3` if `python` is not found.

**1. Clone**

```bash
git clone https://github.com/lmahalova/SmartHost_final.git
cd SmartHost_final
```

**2. Create and activate a virtual environment**

```bash
python -m venv .venv
```

macOS/Linux: `source .venv/bin/activate` · Windows PowerShell: `.venv\Scripts\Activate.ps1` ·
Windows Command Prompt: `.venv\Scripts\activate`

**3. Install and start the backend**

```bash
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

The API runs at http://127.0.0.1:8000 (Swagger UI: `/docs`). The first start creates `data/smarthost.db` with demo
data.

**4. Start the frontend** (second terminal)

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173 and log in with a demo account (section 6).

**5. Run the tests**

```bash
python -m pytest
```

**Windows note:** if the first estimate fails with `Model format error`, delete `models/` and restore it with
`git -c core.autocrlf=false checkout -- models/`.

**Optional — AI explanation (FR-05).** Without a key, "Why this price?" shows a template summary. To let Gemini
write it instead:

1. Copy your key from [Google AI Studio](https://aistudio.google.com/apikey) (the free tier is enough).
2. Put it in `.env` as `GEMINI_API_KEY=...` (see `.env.example`), load it in the terminal that runs the backend with
   `set -a; source .env; set +a`, and check it: `python -m app.ai_explanation --test`
3. Restart the backend. Estimates now say `"summarySource": "ai"`, and the page shows "Written by Gemini".

Gemini only rewords the model's numbers; the price always comes from the trained model. Only apartment details are
sent, never names, emails or tokens. On the free tier, Google may use the requests to improve its products. The
app sends at most 10 requests a minute (the free tier allows 15 a minute and 500 a day) and remembers recent
answers; when the limit is reached or Gemini fails, it shows the template summary instead.

**Optional — full Kaggle data** (for work on the data or the model; not needed to run the app). To compare against
all 167,084 training listings instead of the built-in sample:

1. Download `airbnb_train.csv` from the
   [Kaggle competition page](https://www.kaggle.com/competitions/rental-price-predict/data) and save it as
   `data/raw/airbnb_train.csv` (~370 MB, not in Git).
2. Stop the backend and run:
   ```bash
   python -m scripts.split_dataset
   python -m scripts.import_listings
   ```
3. Start the backend again. After the split changes, rebuild the sample with `python -m scripts.build_market_sample`.

## 6. Authentication and Roles

Register or log in with email and password to get a bearer token (`Authorization: Bearer <token>`). Passwords are
stored as salted PBKDF2 hashes; sessions are stored in SQLite and expire after 7 days or at logout.

| Role | Permissions |
|---|---|
| `host` | Create, view, update and delete **their own** apartments; price estimator |
| `user` | View all apartments and their fair prices; cannot change anything (`403`) |
| `admin` | View and manage all apartments |

Demo accounts (password `demo1234`; the predefined tokens also work without logging in):

| Account | Email | Role | Token |
|---|---|---|---|
| Host A | `host.a@smarthost.test` | host | `user-a-token` |
| Host B | `host.b@smarthost.test` | host | `user-b-token` |
| Demo Guest | `guest@smarthost.test` | user | `guest-token` |
| Administrator | `admin@smarthost.test` | admin | `admin-token` |

A host asking for another host's apartment gets `404`, so other apartments' existence is not revealed.

## 7. API

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/v1/auth/register` | Create a host or user account |
| POST | `/api/v1/auth/login` | Log in (returns a token) |
| GET | `/api/v1/auth/me` | The logged-in account |
| POST | `/api/v1/auth/logout` | End the session |
| GET | `/api/v1/apartments` | List apartments (`page`, `perPage`, `city`, `propertyType`, `roomType`, `minAccommodates`, `ownerId`) |
| GET | `/api/v1/apartments/{apt_id}` | One apartment |
| POST | `/api/v1/apartments` | Create an apartment |
| PUT | `/api/v1/apartments/{apt_id}` | Replace an apartment |
| DELETE | `/api/v1/apartments/{apt_id}` | Delete an apartment |
| GET | `/api/v1/apartments/{apt_id}/estimate` | Price estimate for a saved apartment |
| POST | `/api/v1/estimates` | Price estimate from apartment details (what-if) |
| GET | `/api/v1/options` | Form options: property types, room types, amenities, cities |
| GET | `/api/v1/health` | Health check of the API and database (`200` or `503`) |
| GET | `/api/v1/greeting` | Public HTML greeting page |

Every response uses one JSON envelope: `{"success": true, "message": …, "data": …}` or
`{"success": false, "error": {"code": …, "message": …}}`. Error statuses: `400` validation, `401` not logged in,
`403` forbidden, `404` not found, `409` conflict, `500` server error, `503` database unavailable.

**Examples** (macOS/Linux shell; on Windows use Swagger UI at `/docs` or Postman):

```bash
# List Host A's apartments (Host A sees only their own)
curl -H "Authorization: Bearer user-a-token" http://127.0.0.1:8000/api/v1/apartments

# Create an apartment -> 201 Created
curl -X POST http://127.0.0.1:8000/api/v1/apartments \
  -H "Authorization: Bearer user-a-token" -H "Content-Type: application/json" \
  -d '{"title": "Flat near Hyde Park", "city": "London", "propertyType": "Entire rental unit",
       "roomType": "Entire home/apt", "accommodates": 4, "bedrooms": 2, "beds": 2, "bathrooms": 1,
       "amenities": ["Wifi", "Kitchen"], "nightlyPrice": 120}'

# No token -> 401 Unauthorized
curl http://127.0.0.1:8000/api/v1/apartments

# Another host's apartment -> 404 Not Found (apt_201 belongs to Host B)
curl -H "Authorization: Bearer user-a-token" http://127.0.0.1:8000/api/v1/apartments/apt_201

# A user (guest) trying to delete -> 403 Forbidden
curl -X DELETE -H "Authorization: Bearer guest-token" http://127.0.0.1:8000/api/v1/apartments/apt_101
```

Full reference: `docs/API.md`.

## 8. Demo Data

The first start fills `data/smarthost.db` with the 4 demo accounts, 6 demo apartments (Host A: `apt_101`–`apt_103`,
Host B: `apt_201`, `apt_202`, admin: `apt_301`) and the market sample. Changes are saved. To reset, stop the server
and delete `data/smarthost.db`.

## 9. Testing

`python -m pytest` runs 157 automated test cases (API, auth and roles, validation, database, estimates and the ML
model, similar listings, alerts, monitoring and the watchdog). They use a temporary database and never send Telegram
messages. GitHub Actions runs them and the frontend build on every push to `main`. Manual testing: Swagger UI or
`postman/SmartHost.postman_collection.json`.

## 10. Monitoring and Alerts

The backend logs every request and sends alerts to the team's Telegram chat (`app/monitoring.py`, `app/alerts.py`).
A separate watchdog (`scripts/watchdog.py`) reports when the backend is down, because a crashed server cannot report
itself.

| What | Alert when | Message |
|---|---|---|
| Backend up | 3 failed health checks in a row (checked every minute) | `[ALERT] SmartHost backend is down since HH:MM` |
| Server errors | 5+ HTTP `5xx` responses within 1 minute | `[ALERT] API: N server errors in the last minute` |
| Estimate speed | estimates average more than 4 s over 5 minutes | `[WARNING] Price estimates are slow (avg X.X s)` |
| Price model | more than 5% of predictions fail, or the model cannot load | `[ALERT] Price model is failing (N% errors)` |
| AI explanations | more than 10% of LLM requests fail within 10 minutes | `[WARNING] AI explanation service is failing (N% errors)` |
| Database | any query or connection error | `[ALERT] Cannot connect to the database` |
| Failed logins | 10 failed logins for one account within 5 minutes | `[ALERT] Possible password attack on user #<id>` |
| Unexpected errors | every `500` | `🚨 SmartHost: server error (…)` with the endpoint and error |

Each alert is sent once per incident, then at most every 10 minutes. Messages never include tokens, passwords or
request data. Thresholds can be changed with the `MONITOR_*` variables in `.env.example`.

**Setup**

1. Create a bot with Telegram's **BotFather** and copy its token. Start a chat with the bot (or add it to a group),
   then get the chat id from `https://api.telegram.org/bot<TOKEN>/getUpdates`.
2. Set the variables in the terminal that runs the server (without them, alerts are off):
   - macOS/Linux: `export TELEGRAM_BOT_TOKEN="…"` and `export TELEGRAM_CHAT_ID="…"`
   - Windows PowerShell: `$env:TELEGRAM_BOT_TOKEN="…"` and `$env:TELEGRAM_CHAT_ID="…"`
3. Test: `python -m app.alerts --test` sends a test message.
4. Start the watchdog in another terminal with the same variables:
   `python -m scripts.watchdog --url http://127.0.0.1:8000 --interval 60`

Never commit the token: `.env` is in `.gitignore`.

**Trigger an alert live.** With the server on port 8000. Set `ALERT_COOLDOWN_SECONDS=0` before starting the server
so repeated tests are not held back, and restart the server to reset the counters.

- **Failed logins** — 10 wrong passwords for Host A:

  ```bash
  for i in $(seq 10); do curl -s -o /dev/null -X POST http://127.0.0.1:8000/api/v1/auth/login \
    -H "Content-Type: application/json" -d '{"email":"host.a@smarthost.test","password":"wrong1234"}'; done
  ```

  Windows PowerShell:

  ```powershell
  1..10 | ForEach-Object { try { Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/v1/auth/login -ContentType "application/json" -Body '{"email":"host.a@smarthost.test","password":"wrong1234"}' } catch {} }
  ```

- **Database and server errors** — while the server runs, replace the database file with a folder so SQLite cannot
  open it (macOS/Linux):

  ```bash
  mv data/smarthost.db data/smarthost.db.bak && mkdir data/smarthost.db
  curl http://127.0.0.1:8000/api/v1/health                      # 503 + "Cannot connect to the database"
  for i in 1 2 3 4 5; do curl -s -o /dev/null -H "Authorization: Bearer user-a-token" \
    http://127.0.0.1:8000/api/v1/apartments; done               # five 500s within a minute
  rmdir data/smarthost.db && mv data/smarthost.db.bak data/smarthost.db    # undo
  ```

- **Backend down** — start the watchdog with `--interval 5` and stop the server (Ctrl+C). After 3 failed checks
  (about 15 s) the "down" alert arrives; start the server again for the "recovered" message.
- **Slow estimates** — start the server with `MONITOR_SLOW_ESTIMATE_SECONDS=0` (every estimate counts as slow), then
  open the price estimator or request 3 estimates:

  ```bash
  for i in 1 2 3; do curl -s -o /dev/null -H "Authorization: Bearer user-a-token" \
    http://127.0.0.1:8000/api/v1/apartments/apt_101/estimate; done
  ```

- **AI explanations** — start the server with `GEMINI_API_KEY=wrong`, then change the estimator 10 times (each
  different estimate is one Gemini request). All 10 fail, so the warning arrives; the page keeps the template summary.
- **Price model** — there is no switch to make the model fail, so this rule is covered by automated tests:
  `python -m pytest tests/test_monitoring.py -k model`.

## 11. Frontend

React 18 + Vite in `frontend/`, plain CSS with design tokens (colours, fonts, spacing) as CSS variables in
`src/styles.css`, light and dark mode, responsive down to phone width. `api.js` is the only file that calls the
backend; `components/` holds the pages (landing, apartment list, estimator, price dialog) and their parts.

## 12. Documentation

- `docs/API.md` — full API reference
- `docs/DIAGRAMS.md` — use-case, component, sequence and class diagrams
- `docs/SOFTWARE_ENGINEERING.md` — software engineering practices in this project
- `docs/ML_INTEGRATION.md` — the price model

## 13. Assignment 2

The project started as the Assignment 2 mock REST API: apartment CRUD with predefined tokens, validation,
standardized responses and a greeting page, with data kept in memory. All of it still works; storage moved to
SQLite, real login was added (the predefined tokens still work), and the model and frontend were built on top. The
Assignment 2 team members and their responsibilities are in [CONTRIBUTORS.md](CONTRIBUTORS.md).
