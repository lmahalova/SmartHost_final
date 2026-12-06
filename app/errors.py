"""Error type and the fixed table of error codes used by the API."""
from typing import Optional

# code -> HTTP status. The frontend switches on `error.code`.
ERROR_CODES = {
    "VALIDATION_ERROR": 400,
    "INVALID_JSON": 400,
    "UNAUTHORIZED": 401,
    "FORBIDDEN": 403,
    "NOT_FOUND": 404,
    "METHOD_NOT_ALLOWED": 405,
    "CONFLICT": 409,
    "INTERNAL_ERROR": 500,
    "SERVICE_UNAVAILABLE": 503,
}


class ApiError(Exception):
    """Raised anywhere in the code base; converted to the JSON error envelope."""

    def __init__(self, code: str, message: str, details: Optional[list] = None,
                 headers: Optional[dict] = None):
        super().__init__(message)
        self.code = code
        self.status = ERROR_CODES[code]
        self.message = message
        self.details = details
        self.headers = headers
