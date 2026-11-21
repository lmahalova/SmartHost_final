"""Builders for the success / error JSON envelopes."""
from typing import Any, Optional


def success_body(message: str, data: Any, meta: Optional[dict] = None) -> dict:
    body = {"success": True, "message": message, "data": data}
    if meta is not None:
        body["meta"] = meta
    return body


def error_body(code: str, message: str, details: Optional[list] = None) -> dict:
    error = {"code": code, "message": message}
    if details:  # only validation errors carry details
        error["details"] = details
    return {"success": False, "error": error}
