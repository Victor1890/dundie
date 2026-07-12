"""Global exception handlers — translates all errors to psm ErrorResponse shape."""

from __future__ import annotations

import logging
import os

from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.responses import JSONResponse

from common.schemas.base import ErrorDetail, ErrorResponse

logger = logging.getLogger(__name__)

# Status code → (code, message) mapping — matches psm pattern
_ERROR_SWITCH: dict[int, tuple[str, str]] = {
    400: ("BAD_REQUEST", "Bad request."),
    401: ("UNAUTHENTICATED", "User is not authenticated."),
    404: ("NOT_FOUND", "Resource not found."),
    409: ("CONFLICT", "Request conflict."),
    429: ("RATE_LIMITED", "Too many requests."),
    500: ("INTERNAL_SERVER_ERROR", "Internal server error."),
}


async def http_exception_handler(
    request: Request,
    exc: HTTPException,
) -> JSONResponse:
    """Handle HTTPException — returns ErrorResponse shape."""
    code, message = _ERROR_SWITCH.get(
        exc.status_code,
        ("INTERNAL_SERVER_ERROR", "Internal server error."),
    )

    # Preserve original detail for 400 (field-level validation) and 404/409
    details = None
    if exc.status_code == 400 and isinstance(exc.detail, str):
        details = exc.detail
    elif exc.status_code in (404, 409) and isinstance(exc.detail, str):
        details = exc.detail

    return JSONResponse(
        status_code=exc.status_code,
        content=ErrorResponse(
            error=ErrorDetail(code=code, message=message, details=details)
        ).model_dump(),
    )


async def validation_error_handler(
    request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    """Handle RequestValidationError — returns field-level errors."""
    field_errors: dict[str, str] = {}
    skip_locs = ("body", "query", "path", "header", "cookie")
    for error in exc.errors():
        loc = [p for p in error.get("loc", ()) if p not in skip_locs]
        field_name = ".".join(map(str, loc)) if loc else "field"
        field_errors[field_name] = error.get("msg", "Invalid value")

    return JSONResponse(
        status_code=400,
        content=ErrorResponse(
            error=ErrorDetail(
                code="VALIDATION_ERROR",
                message="Some fields are invalid.",
                details=field_errors,
            )
        ).model_dump(),
    )


async def generic_exception_handler(
    request: Request,
    exc: Exception,
) -> JSONResponse:
    """Handle unhandled exceptions — returns 500."""
    logger.exception("Unhandled exception")

    details = None
    if os.environ.get("DEBUG"):
        details = {"type": type(exc).__name__, "message": str(exc)}

    return JSONResponse(
        status_code=500,
        content=ErrorResponse(
            error=ErrorDetail(
                code="INTERNAL_SERVER_ERROR",
                message="Unexpected error occurred.",
                details=details,
            )
        ).model_dump(),
    )
