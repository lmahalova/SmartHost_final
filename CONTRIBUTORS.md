# SmartHost — Contributors

**Course:** CSCI 3509 — Software Engineering  
**Assignment:** Assignment 2  
**Project:** SmartHost

## Team Members

### 1. Leyla Mahalova

**Student ID:** [15301]  
**GitHub:** [lmahalova](https://github.com/lmahalova)

**Responsibilities:**
- Initialized the Python backend project.
- Configured project dependencies and Git ignore rules.
- Implemented in-memory apartment storage and predefined mock data.
- Developed apartment CRUD business logic.
- Implemented ownership-based access restrictions in the service layer.
- Integrated the API modules with FastAPI routes.

**Main files:**
- `.gitignore`
- `requirements.txt`
- `app/__init__.py`
- `app/store.py`
- `app/service.py`
- `app/main.py`

### 2. Gunel Zeynalzada

**Student ID:** [18217]  
**GitHub:** [Gunel-Zeynalzada](https://github.com/Gunel-Zeynalzada)

**Responsibilities:**
- Implemented mock bearer-token authentication.
- Defined regular user and administrator roles.
- Added authentication error handling for missing and invalid tokens.
- Implemented apartment request-body validation.
- Added validation for required fields, accepted types, allowed values, and numeric limits.
- Implemented query-parameter validation for apartment filtering and pagination.

**Main files:**
- `app/auth.py`
- `app/validation.py`

### 3. Isgandar Jafarli

**Student ID:** [14955]  
**GitHub:** [isgandarjafarli](https://github.com/isgandarjafarli)

**Responsibilities:**
- Implemented standardized JSON success and error response builders.
- Defined reusable API errors and HTTP status mappings.
- Developed project configuration and endpoint descriptions.
- Implemented the responsive HTML greeting page.
- Prepared API documentation and usage instructions.
- Implemented Telegram error alerts for developers: unexpected 500 errors, request IDs, repeat suppression and tests.
- Implemented monitoring and alerting (FR-09): request logging, the health endpoint, the backend watchdog and the
  alert rules for server errors, slow estimates, the price model, AI explanations, the database and failed logins.

**Main files:**
- `app/errors.py`
- `app/responses.py`
- `app/config.py`
- `app/greeting.py`
- `app/alerts.py`
- `app/monitoring.py`
- `scripts/watchdog.py`
- `tests/test_alerts.py`
- `tests/test_monitoring.py`
- `tests/test_watchdog.py`
- `tests/conftest.py`
- `.env.example`
- `README.md`
- `CONTRIBUTORS.md`
- `docs/API.md`
- `postman/SmartHost.postman_collection.json`

