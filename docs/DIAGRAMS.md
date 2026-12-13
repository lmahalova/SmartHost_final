# SmartHost diagrams

All diagrams are drawn from the code (file and function names are given), in Mermaid, which GitHub renders.

1. [Use cases](#1-use-cases): who can do what
2. [Components and layers](#2-components-and-layers)
3. [Sequence: a host requests a price estimate](#3-sequence-a-host-requests-a-price-estimate)
4. [Classes](#4-classes)

---

## 1. Use cases

Mermaid has no use-case diagram type, so actors and use cases are drawn as a flowchart. The rules come from
`app/service.py` (`_sees_all`, `_require_manager`, `_find_accessible`, `_find_manageable`), `app/auth.py`
(`User.can_manage_apartments`) and `app/accounts.py` (`SELF_REGISTER_ROLES = ("host", "user")`).

```mermaid
flowchart LR
    Visitor(["Visitor<br/>(not logged in)"])
    Host(["Host<br/>role: host"])
    Guest(["User / guest<br/>role: user"])
    Admin(["Admin<br/>role: admin"])

    subgraph Public["Public, no token"]
        UC1["Register as host or user"]
        UC2["Log in"]
        UC3["View greeting page,<br/>health and form options"]
    end

    subgraph Account["Any logged-in account"]
        UC4["See own account (me)<br/>and log out"]
    end

    subgraph Apartments["Apartments"]
        UC5["List and view OWN apartments"]
        UC6["Create apartment"]
        UC7["Update / delete OWN apartment"]
        UC8["List and view ALL apartments"]
        UC9["Update / delete ANY apartment"]
    end

    subgraph Prices["Prices"]
        UC10["See estimated price of an<br/>apartment they can view"]
        UC11["Price estimator:<br/>what-if estimate and suggestions"]
    end

    Visitor --> UC1 & UC2 & UC3
    Host --> UC4 & UC5 & UC6 & UC7 & UC10 & UC11
    Guest --> UC4 & UC8 & UC10
    Admin --> UC4 & UC6 & UC8 & UC9 & UC10 & UC11
```

| Rule in the code | Effect |
|---|---|
| `_sees_all(user)` is true for admin and user (guest) | they list and view every apartment; a host sees only apartments with `ownerId == user.id` |
| `_require_manager(user)` (host or admin) | a guest's create / update / delete returns `403 FORBIDDEN` |
| `_find_accessible` | a host asking for another host's apartment gets `404 NOT_FOUND` (it is not revealed) |
| `estimate_price` checks `user.can_manage_apartments` | the free-form estimator (`POST /estimates`) is for hosts and admins only (`403` for guests) |
| `SELF_REGISTER_ROLES = ("host", "user")` | nobody can register as admin |

---

## 2. Components and layers

```mermaid
flowchart TB
    subgraph Browser["Browser"]
        UI["React frontend (Vite)<br/>frontend/src/App.jsx, components/"]
        API_JS["REST client<br/>frontend/src/api.js"]
        UI --> API_JS
    end

    API_JS -- "HTTP JSON /api/v1/*<br/>(Vite proxy in development)" --> ROUTES

    subgraph Backend["FastAPI backend (app/)"]
        MW["RequestMonitor middleware<br/>app/monitoring.py"]
        ROUTES["REST API: routes, auth dependency,<br/>error handlers<br/>app/main.py, app/auth.py, app/responses.py, app/errors.py"]
        SERVICE["Business rules and roles<br/>app/service.py<br/>(validation: app/validation.py)"]
        DATA["Data access<br/>app/store.py (ApartmentStore)<br/>app/accounts.py (AccountStore)<br/>app/market_data.py"]
        DB_PY["SQLite connection and schema<br/>app/database.py, app/schema.sql"]

        PRICING["Price estimate<br/>app/pricing.py"]
        ML["Trained LightGBM model<br/>ml/predict.py + models/"]

        MON["Alert rules<br/>app/monitoring.py (Monitor)"]
        ALERTS["Telegram sender<br/>app/alerts.py (Alerter)"]

        MW --> ROUTES --> SERVICE --> DATA --> DB_PY
        SERVICE --> PRICING --> ML
        PRICING --> DATA
        MW -. "status, duration" .-> MON
        ROUTES -. "unexpected 500" .-> ALERTS
        DB_PY -. "SQLite errors" .-> MON
        DATA -. "failed logins" .-> MON
        SERVICE -. "tracked_prediction()" .-> MON
        MON --> ALERTS
    end

    DB_PY --> SQLITE[("data/smarthost.db<br/>users, sessions, apartments,<br/>market_listings, app_metadata")]
    SAMPLE["data/sample/market_sample.csv.gz"] -. "loaded on first start<br/>(app/market_sample.py)" .-> SQLITE
    ALERTS --> TG(["Telegram Bot API"])

    WATCHDOG["scripts/watchdog.py<br/>(separate process)"] -- "GET /api/v1/health every minute" --> ROUTES
    WATCHDOG --> TG
```

---

## 3. Sequence: a host requests a price estimate

The host changes a field in the estimator (`Estimator.jsx`). After a 350 ms pause (`DEBOUNCE_MS`) the frontend sends
`POST /api/v1/estimates`.

```mermaid
sequenceDiagram
    autonumber
    actor Host
    participant UI as Estimator.jsx
    participant Client as api.js
    participant MW as RequestMonitor
    participant Route as main.create_estimate
    participant Auth as auth.authenticate
    participant Accounts as AccountStore
    participant Service as service.estimate_price
    participant Pricing as pricing.estimate
    participant Market as market_data
    participant DB as SQLite
    participant Model as ml.predict (LightGBM)

    Host->>UI: changes a field (e.g. adds an amenity)
    UI->>UI: wait 350 ms (debounce)
    UI->>Client: api.estimate(token, features)
    Client->>MW: POST /api/v1/estimates (Bearer token, JSON body)
    MW->>Route: forward request, start timer
    Route->>Auth: current_user(Authorization header)
    Auth->>Accounts: account_for_token(token)
    Accounts->>DB: SELECT user by SHA-256 of token (session not expired)
    DB-->>Accounts: user row
    Accounts-->>Route: User (role host)
    Route->>Service: estimate_price(user, body)
    Service->>Service: user.can_manage_apartments? (else 403)
    Service->>Service: validate_estimate_input(body) (else 400 with field details)
    Service->>Pricing: estimate(features) inside monitoring.tracked_prediction()
    Pricing->>Market: market_candidates(city)
    Market->>DB: SELECT listings in the same city
    alt market listings available
        DB-->>Market: rows
        Market-->>Pricing: candidates (5 most similar are kept)
    else table empty
        Market-->>Pricing: MarketDataUnavailable (503 type)
        Pricing->>Pricing: continue with model only (range ±20%)
    end
    Pricing->>Model: explain_price(features, kind, missing amenities)
    Model-->>Pricing: prediction, TreeSHAP contributions, what-if deltas
    Pricing-->>Service: price, range, factors, comparables, suggestions
    Service-->>Route: result
    Route-->>MW: 200 {success, message, data}
    MW->>MW: log request, monitor.record_request(status, duration)
    MW-->>Client: HTTP 200 JSON
    Client-->>UI: data
    UI-->>Host: EstimateResult shows price, why, suggestions, similar listings
```

Errors follow the same path back: an `ApiError` raised anywhere becomes the JSON error envelope in the
`ApiError` handler of `app/main.py`; an unexpected exception becomes a generic `500` and, through `Alerter`,
a Telegram alert.

---

## 4. Classes

The main classes with their key methods (`app/store.py`, `app/accounts.py`, `app/auth.py`, `app/errors.py`,
`app/alerts.py`, `app/monitoring.py`).

```mermaid
classDiagram
    class ApartmentStore {
        +all() list
        +get(apt_id) dict
        +insert(owner_id, data) dict
        +replace(apt_id, data) dict
        +delete(apt_id) None
    }
    class AccountStore {
        +get(account_id) dict
        +find_by_email(email) dict
        +create(name, email, password, role) dict
        +open_session(account_id) str
        +account_for_token(token) dict
        +close_session(token) None
    }
    class User {
        +id: str
        +name: str
        +role: str
        +email: str
        +is_admin() bool
        +is_host() bool
        +is_guest() bool
        +can_manage_apartments() bool
    }
    class ApiError {
        +code: str
        +status: int
        +message: str
        +details: list
        +headers: dict
    }
    class Exception
    class AlertSettings {
        +bot_token
        +chat_id
        +enabled() bool
        +from_env(env) AlertSettings
    }
    class Alerter {
        +settings: AlertSettings
        -_transport
        -_clock
        +enabled() bool
        +prepare(method, route, exc, request_id) Alert
        +prepare_message(key, text, when) Alert
        +deliver(alert) bool
        +send(text) bool
    }
    class MonitorSettings {
        +from_env(env) MonitorSettings
    }
    class SlidingWindow {
        +add(now, value)
        +prune(now)
        +values(now) list
    }
    class Monitor {
        +settings: MonitorSettings
        -_clock
        -_alerter
        +record_request(method, route, status, duration)
        +record_prediction(ok)
        +record_model_load_failure()
        +record_llm_result(ok)
        +record_db_error(exc)
        +record_failed_login(account_id, email)
        +stats() dict
    }
    class RequestMonitor {
        +app
        +__call__(scope, receive, send)
    }

    Exception <|-- ApiError
    Alerter --> AlertSettings : configured by
    Monitor --> MonitorSettings : configured by
    Monitor *-- SlidingWindow : one per rule
    Monitor --> Alerter : sends alerts through
    RequestMonitor ..> Monitor : record_request() via _finish_request
    AccountStore ..> User : rows become User in auth.authenticate
    ApartmentStore ..> ApiError : raises CONFLICT / NOT_FOUND
```

Notes:
- `User` is a frozen dataclass; `is_admin`, `is_host`, `is_guest` and `can_manage_apartments` are properties.
- `Alerter` receives its `transport` (the Telegram call) and `clock` as constructor parameters, and `Monitor`
  receives its `clock`, `alerter` and `dispatch`, so the tests pass fakes instead of calling Telegram
  (dependency injection).
- Both stores open a SQLite connection per call through `database.connect_db()`.
