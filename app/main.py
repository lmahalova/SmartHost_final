"""FastAPI wiring: routes, header/query/body extraction, error envelopes.

All real logic lives in service.py / validation.py / auth.py.
"""
import logging
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import Depends, FastAPI, Header, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from starlette.background import BackgroundTask
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import accounts, alerts, monitoring, pricing, saved_estimates, service
from .auth import User, authenticate, bearer_token
from .config import API_VERSION, PROJECT_NAME
from .dataset_schema import REQUIRED_FEATURES
from .database import initialize_application, ping
from .errors import ApiError
from .greeting import render_greeting
from .responses import error_body, success_body
from .validation import APARTMENT_BODY_SCHEMA, parse_json_body

logger = logging.getLogger("smarthost")

@asynccontextmanager
async def lifespan(app: FastAPI):
    monitoring.configure_logging()
    initialize_application()
    yield


app = FastAPI(
    lifespan=lifespan,
    title=f"{PROJECT_NAME} API",
    version="1.0.0",
    description="Register / log in at /api/v1/auth to get a bearer token. Roles: host (manages own "
                "apartments), user (views all apartments and their estimated prices), admin. "
                "Demo tokens: user-a-token, user-b-token (hosts), guest-token (user), admin-token.",
)

# Logs every request and feeds the monitoring rules (error rate, slow estimates); see app/monitoring.py.
app.add_middleware(monitoring.RequestMonitor)

BODY_DOC = {"requestBody": {"required": True,
                            "content": {"application/json": {"schema": APARTMENT_BODY_SCHEMA}}}}

_ESTIMATE_PROPS = {k: v for k, v in APARTMENT_BODY_SCHEMA["properties"].items()
                   if k in pricing.ESTIMATE_FIELDS}
_ESTIMATE_PROPS["season"] = {"type": "string", "enum": list(pricing.SEASONS), "default": "mid"}
def _json_body(schema: dict) -> dict:
    return {"requestBody": {"required": True, "content": {"application/json": {"schema": schema}}}}


REGISTER_DOC = _json_body({
    "type": "object", "required": list(accounts.REGISTER_FIELDS), "additionalProperties": False,
    "properties": {
        "name": {"type": "string", "minLength": 2, "maxLength": 60, "example": "Aysel Mammadova"},
        "email": {"type": "string", "format": "email", "example": "aysel@example.com"},
        "password": {"type": "string", "minLength": 8, "example": "secret123",
                     "description": "8-128 characters, letters and numbers"},
        "role": {"type": "string", "enum": list(accounts.SELF_REGISTER_ROLES),
                 "description": "host = manages own apartments; user = views apartments and prices"},
    }})
LOGIN_DOC = _json_body({
    "type": "object", "required": list(accounts.LOGIN_FIELDS), "additionalProperties": False,
    "properties": {"email": {"type": "string", "example": "host.a@smarthost.test"},
                   "password": {"type": "string", "example": "demo1234"}}})

ESTIMATE_BODY_DOC = {"requestBody": {"required": True, "content": {"application/json": {"schema": {
    "type": "object", "required": list(REQUIRED_FEATURES),
    "additionalProperties": False, "properties": _ESTIMATE_PROPS}}}}}


# ---------------------------------------------------------------- errors ----
@app.exception_handler(ApiError)
async def handle_api_error(request: Request, exc: ApiError):
    return JSONResponse(status_code=exc.status,
                        content=error_body(exc.code, exc.message, exc.details),
                        headers=exc.headers)


@app.exception_handler(StarletteHTTPException)
async def handle_http_exception(request: Request, exc: StarletteHTTPException):
    """Unknown paths (404) and wrong methods (405) raised by the router."""
    if exc.status_code == 404:
        code, msg = "NOT_FOUND", "The requested endpoint does not exist."
    elif exc.status_code == 405:
        code, msg = "METHOD_NOT_ALLOWED", "This HTTP method is not supported for this endpoint."
    else:
        code, msg = "INTERNAL_ERROR", "The request could not be processed."
    return JSONResponse(status_code=exc.status_code, content=error_body(code, msg),
                        headers=getattr(exc, "headers", None))


@app.exception_handler(RequestValidationError)
async def handle_framework_validation(request: Request, exc: RequestValidationError):
    details = [{"field": ".".join(str(p) for p in e["loc"][1:]) or "request", "message": e["msg"]}
               for e in exc.errors()]
    return JSONResponse(status_code=400,
                        content=error_body("VALIDATION_ERROR",
                                           "The request contains invalid or missing fields.", details))


@app.exception_handler(Exception)
async def handle_unexpected(request: Request, exc: Exception):
    request_id = alerts.new_request_id()
    logger.exception("Unhandled error (request %s)", request_id)  # full detail only in the server log
    # Telegram alert for the developers (off unless configured); sent after the response, never blocks it.
    alert = alerts.alerter.prepare(method=request.method,
                                   route=alerts.route_template(request.scope, request.url.path),
                                   exc=exc, request_id=request_id)
    return JSONResponse(status_code=500,
                        content=error_body("INTERNAL_ERROR", "An unexpected error occurred. Please try again later."),
                        headers={"X-Request-ID": request_id},
                        background=BackgroundTask(alerts.alerter.deliver, alert) if alert else None)


# ------------------------------------------------------------------ auth ----
def current_user(authorization: Optional[str] = Header(default=None)) -> User:
    return authenticate(authorization)


def _user_view(user: User) -> dict:
    return {"id": user.id, "name": user.name, "email": user.email, "role": user.role}


@app.post("/api/v1/auth/register", status_code=201, tags=["auth"], openapi_extra=REGISTER_DOC)
async def register(request: Request):
    """Create a host or user account and log it in (returns a session token)."""
    result = accounts.register(parse_json_body(await request.body()))
    return JSONResponse(status_code=201, content=success_body("Account created successfully.", result))


@app.post("/api/v1/auth/login", tags=["auth"], openapi_extra=LOGIN_DOC)
async def login(request: Request):
    result = accounts.login(parse_json_body(await request.body()))
    return JSONResponse(content=success_body("Logged in successfully.", result))


@app.get("/api/v1/auth/me", tags=["auth"])
def me(user: User = Depends(current_user)):
    return JSONResponse(content=success_body("Current user retrieved successfully.", _user_view(user)))


@app.post("/api/v1/auth/logout", tags=["auth"])
def logout(authorization: Optional[str] = Header(default=None)):
    authenticate(authorization)                    # 401 for missing / invalid tokens
    accounts.logout(bearer_token(authorization))   # demo tokens simply stay valid
    return JSONResponse(content=success_body("Logged out successfully.", None))


# ---------------------------------------------------------------- routes ----
@app.get("/api/v1/greeting", response_class=HTMLResponse, tags=["greeting"])
def greeting():
    return HTMLResponse(content=render_greeting(), media_type="text/html; charset=utf-8")


@app.get("/api/v1/health", tags=["monitoring"])
def health():
    """Public: is the API up and does the database answer? Polled by scripts/watchdog.py."""
    if ping():
        return JSONResponse(content=success_body("SmartHost is healthy.", {"status": "ok", "database": "ok"}))
    return JSONResponse(status_code=503, content=error_body(
        "SERVICE_UNAVAILABLE", "SmartHost is not healthy: the database check failed.",
        [{"field": "database", "message": "The database did not answer a test query (SELECT 1)."}]))


@app.get("/api/v1/apartments", tags=["apartments"])
def list_apartments(request: Request, user: User = Depends(current_user)):
    items, meta = service.list_apartments(user, dict(request.query_params))
    return JSONResponse(content=success_body("Apartments retrieved successfully.", items, meta))


@app.get("/api/v1/apartments/{apt_id}", tags=["apartments"])
def get_apartment(apt_id: str, user: User = Depends(current_user)):
    item = service.get_apartment(user, apt_id)
    return JSONResponse(content=success_body("Apartment retrieved successfully.", item))


@app.post("/api/v1/apartments", status_code=201, tags=["apartments"], openapi_extra=BODY_DOC)
async def create_apartment(request: Request, user: User = Depends(current_user)):
    item = service.create_apartment(user, await request.body())
    return JSONResponse(status_code=201,
                        content=success_body("Apartment created successfully.", item),
                        headers={"Location": f"/api/{API_VERSION}/apartments/{item['id']}"})


@app.put("/api/v1/apartments/{apt_id}", tags=["apartments"], openapi_extra=BODY_DOC)
async def update_apartment(apt_id: str, request: Request, user: User = Depends(current_user)):
    item = service.update_apartment(user, apt_id, await request.body())
    return JSONResponse(content=success_body("Apartment updated successfully.", item))


@app.delete("/api/v1/apartments/{apt_id}", tags=["apartments"])
def delete_apartment(apt_id: str, user: User = Depends(current_user)):
    service.delete_apartment(user, apt_id)
    return JSONResponse(content=success_body("Apartment deleted successfully.", None))


# ------------------------------------------------------------- estimates ----
@app.get("/api/v1/options", tags=["estimates"])
def form_options():
    """Public: allowed property types, amenities, seasons and known cities (for the UI forms)."""
    return JSONResponse(content=success_body("Form options retrieved successfully.",
                                             pricing.form_options()))


@app.post("/api/v1/estimates", tags=["estimates"], openapi_extra=ESTIMATE_BODY_DOC)
async def create_estimate(request: Request, user: User = Depends(current_user)):
    body = await request.body()
    # In a worker thread: the estimate may wait for Gemini (FR-05), which must not block other requests.
    result = await run_in_threadpool(service.estimate_price, user, body)
    return JSONResponse(content=success_body("Price estimated successfully.", result))


@app.get("/api/v1/apartments/{apt_id}/estimate", tags=["estimates"])
def apartment_estimate(apt_id: str, request: Request, user: User = Depends(current_user)):
    result = service.estimate_apartment(user, apt_id, dict(request.query_params))
    return JSONResponse(content=success_body("Price estimated successfully.", result))


# ------------------------------------------------------- saved estimates ----
SAVE_ESTIMATE_DOC = {"requestBody": {"required": True, "content": {"application/json": {"schema": {
    "type": "object", "required": list(REQUIRED_FEATURES), "additionalProperties": False,
    "properties": {**_ESTIMATE_PROPS,
                   "apartmentId": {"type": "string", "example": "apt_101",
                                   "description": "optional: the host's apartment this estimate belongs to"}}}}}}}


@app.post("/api/v1/saved-estimates", status_code=201, tags=["estimates"], openapi_extra=SAVE_ESTIMATE_DOC)
async def create_saved_estimate(request: Request, user: User = Depends(current_user)):
    """Hosts: calculate an estimate and keep it (table price_estimates)."""
    body = await request.body()
    item = await run_in_threadpool(saved_estimates.save_estimate, user, body)
    return JSONResponse(status_code=201, content=success_body("Estimate saved successfully.", item),
                        headers={"Location": f"/api/{API_VERSION}/saved-estimates/{item['id']}"})


@app.get("/api/v1/saved-estimates", tags=["estimates"])
def list_saved_estimates(user: User = Depends(current_user)):
    items = saved_estimates.list_saved(user)
    return JSONResponse(content=success_body("Saved estimates retrieved successfully.", items,
                                             meta={"total": len(items)}))


@app.get("/api/v1/saved-estimates/{estimate_id}", tags=["estimates"])
def get_saved_estimate(estimate_id: str, user: User = Depends(current_user)):
    return JSONResponse(content=success_body("Saved estimate retrieved successfully.",
                                             saved_estimates.get_saved(user, estimate_id)))


@app.delete("/api/v1/saved-estimates/{estimate_id}", tags=["estimates"])
def delete_saved_estimate(estimate_id: str, user: User = Depends(current_user)):
    saved_estimates.delete_saved(user, estimate_id)
    return JSONResponse(content=success_body("Saved estimate deleted successfully.", None))
