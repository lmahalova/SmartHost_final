# Software engineering in SmartHost

What this file is: a map from the software engineering concepts of CSCI 3509 to where SmartHost applies them, with the file that shows it. Use it to prepare the presentation and to answer "where did you do X?". The last section lists what is still missing.

Section numbers like "README section 6" refer to the project [`README.md`](../README.md).

## 1. Process and teamwork

| Concept | Where in SmartHost | Evidence |
|---|---|---|
| Incremental, iterative development | Built in assignments and numbered features (for example FR-05, FR-09), each added on top of a working version | README sections 2 and 10 |
| Version control and branching | Every feature on its own branch, merged through pull requests | Pull requests on GitHub |
| Code review | Pull requests before merging into `main` | GitHub pull request history |
| Division of work | Each member owns an area (storage and CRUD; authentication and validation; responses, errors, documentation, alerts and monitoring) | `CONTRIBUTORS.md`, Git history |
| Configuration management | Settings come from environment variables; `.env.example` lists them; `.env` is ignored by git | `.env.example`, `.gitignore` |
| Continuous integration | Every push and pull request to `main` runs the backend tests and the frontend build on GitHub Actions | `.github/workflows/ci.yml`, README section 9 |

## 2. Requirements

| Concept | Where in SmartHost | Evidence |
|---|---|---|
| Functional requirements | Numbered requirements, for example FR-05 (AI explanation), FR-07 (pricing suggestions) and FR-09 (monitoring and alerting) | README sections 2 and 10 |
| Non-functional requirements | Response time (alert when price estimates average over 4 s), reliability (health check, watchdog), security (hashed passwords, roles) | `app/monitoring.py`, `scripts/watchdog.py`, `app/accounts.py` |
| Actors and roles | Three roles: host, user (guest) and admin, each with different permissions | `app/service.py`, README section 6, `docs/DIAGRAMS.md` (use cases) |

## 3. Architecture

| Concept | Where in SmartHost | Evidence |
|---|---|---|
| Client–server | React frontend (Vite) calls a REST API (FastAPI) | `frontend/src/api.js`, `app/main.py` |
| Layered architecture | Routes and HTTP handling → business rules → data access → database connection | `app/main.py` → `app/service.py` → `app/store.py` / `app/accounts.py` → `app/database.py`; `docs/DIAGRAMS.md` (components) |
| REST API design | Versioned resource paths (`/api/v1/apartments`, `/api/v1/estimates`), standard HTTP methods and status codes | `docs/API.md` (section 5 lists status-code coverage) |
| Standard response format | Every response uses one success or error envelope | `app/responses.py`, README section 7 |
| Separate ML component | Training and prediction live in their own package, apart from the web layer | `ml/`, `models/`, `docs/ML_INTEGRATION.md` |

## 4. Design principles

| Principle | Where in SmartHost | Evidence |
|---|---|---|
| Single responsibility (S in SOLID) | One module per job: input validation, error type, response format, alerts, monitoring, currency, market data | `app/validation.py`, `app/errors.py`, `app/responses.py`, `app/alerts.py`, `app/monitoring.py`, `app/currency.py`, `app/market_data.py` |
| Open/closed (O) | Alert thresholds are changed through `MONITOR_*` settings, and Telegram alerts are switched on with their token, without code changes; the trained price model plugs in behind `pricing.estimate()` without changing `service.py` | `.env.example` (monitoring settings), `app/monitoring.py` (`MonitorSettings.from_env`), README section 10 |
| Dependency inversion (D) | `Alerter` receives its transport and clock as parameters (and `Monitor` its clock, alerter and dispatch), so tests pass fakes instead of calling Telegram | `app/alerts.py` (`Alerter.__init__`), `app/monitoring.py` (`Monitor.__init__`), `tests/test_alerts.py` |
| Liskov and interface segregation (L, I) | The code uses very little inheritance (mostly modules and small classes), so these two apply little. Say so honestly if asked. | — |
| Separation of concerns | Validation, business rules and storage are separate; the frontend only talks to the API through `api.js` | `app/validation.py`, `app/service.py`, `app/store.py`, `frontend/src/api.js` |
| DRY (don't repeat yourself) | One error type and one handler for all API errors; one response envelope | `app/errors.py`, exception handlers in `app/main.py` |

## 5. Design patterns

| Pattern | Where in SmartHost | Evidence |
|---|---|---|
| Repository | `ApartmentStore` and `AccountStore` hide SQL behind methods | `app/store.py`, `app/accounts.py` |
| Dependency injection | The logged-in user is resolved once (`current_user`, through FastAPI `Depends`) and handed to the routes; `Alerter` gets its transport injected | `app/main.py`, `app/alerts.py` |
| Decorator and context manager | `tracked_prediction()` and `tracked_llm_call()` are context managers that wrap calls to count successes and failures; the `_never_raises` decorator wraps the monitoring methods | `app/monitoring.py` |
| Middleware | Every request is timed and logged in one place | `RequestMonitor` in `app/monitoring.py` |
| Observer-style alerting | Monitors watch events and send alerts when a rule is broken | `app/monitoring.py`, `app/alerts.py` |

## 6. Quality: testing, validation, errors, monitoring

| Concept | Where in SmartHost | Evidence |
|---|---|---|
| Unit and integration tests | 151 pytest test functions in 16 files, 157 test cases with parameters (API, auth, estimates, ML integration, market sample, persistence, alerts, monitoring, watchdog and more) | `tests/` |
| Continuous integration | GitHub Actions runs `pytest` (Python 3.10) and `npm ci` + `npm run build` (Node 20) on every push and pull request to `main` | `.github/workflows/ci.yml` |
| Input validation | Every request body and query parameter is checked, with field-level error messages | `app/validation.py`, `app/accounts.py` |
| Error handling | One `ApiError` type, mapped to status codes by central exception handlers; unexpected errors return a safe 500 and trigger an alert | `app/errors.py`, `app/main.py` |
| Monitoring and observability | Request logs, health endpoint, watchdog, alert rules (error rate, slow estimates, model, AI explanation, database, failed logins) | `app/monitoring.py`, `GET /api/v1/health`, `scripts/watchdog.py` |
| Manual testing | Postman collection and Swagger UI | `postman/`, README sections 5 and 9 |

## 7. Security and privacy

| Concept | Where in SmartHost | Evidence |
|---|---|---|
| Password storage | PBKDF2-SHA256 with a random salt per password and 120,000 iterations; never plain text | `app/accounts.py` |
| Authentication | Bearer session tokens; only a SHA-256 hash of each token is stored in SQLite, and sessions expire after 7 days | `app/auth.py`, `app/accounts.py`, README section 6 |
| Authorization | Role checks and ownership checks (hosts edit only their own apartments) | `app/service.py` |
| Secrets | Tokens and keys only in environment variables, never in the repository | `.env.example`, `.gitignore` |

## 8. Professional ethics (ACM/IEEE Software Engineering Code of Ethics)

| Principle | Where in SmartHost |
|---|---|
| Public interest and honesty | The app tells users when something is uncertain: the dataset currency is unverified, and the explanation is a template, not AI. These caveats stay visible. |
| Product quality | Tests, validation and monitoring before claiming a feature works |
| Fairness to users | The price comes with its reasons ("Why this price?") and comparable listings, so a host can judge it instead of trusting a black box |
| Data attribution | The Kaggle dataset is linked and named as the data source (README section 2, `data/sample/README.md`) |
| Colleagues and credit | Each member's contribution is listed; commits carry their author's name (`CONTRIBUTORS.md`, Git history) |

## 9. Documentation

| Document | Purpose |
|---|---|
| `README.md` | Overview, setup, endpoints, limitations, alerts and monitoring, frontend, CI, Assignment 2 history |
| `docs/API.md` | Full API reference |
| `docs/ML_INTEGRATION.md`, `docs/NORMALIZATION.md`, `docs/OPTIMIZATION.md`, `docs/CURRENCY_DISPLAY.md`, `docs/persistent_storage.md` | Design notes for the model, data and storage |
| `data/sample/README.md` | The built-in sample of Kaggle training listings |
| `docs/DIAGRAMS.md` | Use-case, component, sequence and class diagrams |
| `docs/SOFTWARE_ENGINEERING.md` | This map |
| `postman/SmartHost.postman_collection.json` | Ready-made API requests |

## 10. Still open

1. FR-05 (AI explanation with the Claude API): the explanation is still a template; the monitoring hooks exist (`monitoring.tracked_llm_call()`).
2. Frontend tests: only the build is checked in CI.
