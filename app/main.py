"""FastAPI wiring: routes, header/query/body extraction, error envelopes.

All real logic lives in service.py / validation.py / auth.py.
"""
import logging
from typing import Optional

from fastapi import Depends, FastAPI, Header, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import pricing, service
from .auth import User, authenticate
from .config import API_VERSION, PROJECT_NAME
from .dataset_schema import REQUIRED_FEATURES
from .errors import ApiError
from .greeting import render_greeting
from .responses import error_body, success_body
from .validation import APARTMENT_BODY_SCHEMA

logger = logging.getLogger("smarthost")

app = FastAPI(
    title=f"{PROJECT_NAME} API",
    version="1.0.0",
    description="Assignment 2 prototype: mocked data, bearer tokens (user-a-token, "
                "user-b-token, admin-token), role-based access.",
)

BODY_DOC = {"requestBody": {"required": True,
                            "content": {"application/json": {"schema": APARTMENT_BODY_SCHEMA}}}}

_ESTIMATE_PROPS = {k: v for k, v in APARTMENT_BODY_SCHEMA["properties"].items()
                   if k in pricing.ESTIMATE_FIELDS}
_ESTIMATE_PROPS["season"] = {"type": "string", "enum": list(pricing.SEASONS), "default": "mid"}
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
    logger.exception("Unhandled error")  # full detail only in the server log
    return JSONResponse(status_code=500,
                        content=error_body("INTERNAL_ERROR", "An unexpected error occurred. Please try again later."))


# ------------------------------------------------------------------ auth ----
def current_user(authorization: Optional[str] = Header(default=None)) -> User:
    return authenticate(authorization)


# ---------------------------------------------------------------- routes ----
@app.get("/api/v1/greeting", response_class=HTMLResponse, tags=["greeting"])
def greeting():
    return HTMLResponse(content=render_greeting(), media_type="text/html; charset=utf-8")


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
    result = service.estimate_price(user, await request.body())
    return JSONResponse(content=success_body("Price estimated successfully.", result))


@app.get("/api/v1/apartments/{apt_id}/estimate", tags=["estimates"])
def apartment_estimate(apt_id: str, request: Request, user: User = Depends(current_user)):
    result = service.estimate_apartment(user, apt_id, dict(request.query_params))
    return JSONResponse(content=success_body("Price estimated successfully.", result))
