"""Project-wide constants: project info, team, and the endpoint catalogue.

EDIT THE TEAM LIST below (student IDs + what each member built) before submitting.
The greeting page and CONTRIBUTORS.md must match your real Git history.
"""

PROJECT_NAME = "SmartHost"
API_VERSION = "v1"
PROJECT_DESCRIPTION = (
    "SmartHost helps owners of Airbnb-style apartments choose a fair nightly "
    "rental price. Owners describe their apartment, and (in later assignments) a "
    "machine learning model estimates the price and an AI assistant explains it. "
    "This prototype exposes the apartments API with mocked data, token-based "
    "authentication and role-based authorization."
)

TEAM = [
    {
        "name": "Leyla Mahalova",
        "student_id": "15301",
        "summary": "Project setup, mock apartment storage, CRUD business logic, and API integration",
    },
    {
        "name": "Gunel Zeynalzada",
        "student_id": "18217",
        "summary": "Mock authentication, input validation, authorization testing, and automated tests",
    },
    {
        "name": "Isgandar Jafarli",
        "student_id": "14955",
        "summary": "Standardized API responses, error handling, HTML greeting page, documentation, Telegram error alerts, and monitoring",
    },
]

ENDPOINTS = [
    ("GET", "/api/v1/greeting", "This HTML page: project info, team, endpoints and status (no token needed)."),
    ("GET", "/api/v1/health", "Health check for monitoring: API and database status (no token needed)."),
    ("POST", "/api/v1/auth/register", "Create a host or user account; returns a bearer token (no token needed)."),
    ("POST", "/api/v1/auth/login", "Log in with email and password; returns a bearer token (no token needed)."),
    ("GET", "/api/v1/auth/me", "The logged-in account (id, name, email, role)."),
    ("POST", "/api/v1/auth/logout", "End the current session."),
    ("GET", "/api/v1/apartments", "List apartments (hosts: own; users and admin: all). Supports filters and pagination."),
    ("GET", "/api/v1/apartments/{id}", "Get one apartment by id."),
    ("POST", "/api/v1/apartments", "Create an apartment owned by the caller (hosts and admin)."),
    ("PUT", "/api/v1/apartments/{id}", "Replace an existing apartment (its host or admin)."),
    ("DELETE", "/api/v1/apartments/{id}", "Delete an apartment (its host or admin)."),
    ("GET", "/api/v1/apartments/{id}/estimate", "Estimated nightly price of a saved apartment (optional ?season=low|mid|high)."),
    ("POST", "/api/v1/estimates", "Estimate a nightly price from apartment details, what-if analysis (hosts and admin)."),
    ("GET", "/api/v1/options", "Form options: property types, room types, amenities, seasons, cities (no token needed)."),
]
