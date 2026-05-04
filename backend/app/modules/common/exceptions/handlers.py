from http import HTTPStatus
from typing import Any, Dict, Optional

from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field


class ErrorDetail(BaseModel):
    """Standardized error response format matching API contract."""

    code: str = Field(
        ..., description="Error code (e.g., UNAUTHENTICATED, VALIDATION_ERROR)"
    )
    message: str = Field(..., description="Human-readable error message")
    details: Optional[Dict[str, Any]] | Optional[str] = Field(
        default=None,
        description="Additional error details (e.g., validation field errors)",
    )


class ErrorResponse(BaseModel):
    """Standardized error response wrapper.

    Used for all error responses, following the pattern:
    {
        "error": {
            "code": "...",
            "message": "...",
            "details": {...}
        }
    }
    """

    error: ErrorDetail


async def http_exception_handler(request, exc):
    """Handles HTTP exceptions."""
    if isinstance(exc.detail, dict) and "error" in exc.detail:
        # Already in correct format, return as-is
        return JSONResponse(status_code=exc.status_code, content=exc.detail)

    # Otherwise, wrap in error format
    ERROR_SWITCH: Dict = {
        HTTPStatus.UNAUTHORIZED: {
            "code": "UNAUTHORIZED",
            "message": "User is not authenticated.",
            "details": None,
        },
        HTTPStatus.TOO_MANY_REQUESTS: {
            "code": "TOO_MANY_REQUESTS",
            "message": "Too many requests.",
            "details": None,
        },
        HTTPStatus.INTERNAL_SERVER_ERROR: {
            "code": "INTERNAL_SERVER_ERROR",
            "message": "Internal server error.",
            "details": None,
        },
        HTTPStatus.BAD_REQUEST: {
            "code": "BAD_REQUEST",
            "message": "Bad request error.",
            "details": exc.detail,
        },
        HTTPStatus.FORBIDDEN: {
            "code": "FORBIDDEN",
            "message": "Forbidden access.",
            "details": None,
        },
        HTTPStatus.CONFLICT: {
            "code": "CONFLICT",
            "message": "Request conflict.",
            "details": None,
        },
    }
    error_response = ErrorResponse(
        error=ERROR_SWITCH.get(
            HTTPStatus(exc.status_code), HTTPStatus.INTERNAL_SERVER_ERROR
        )
    )
    return JSONResponse(
        status_code=exc.status_code,
        content=error_response.model_dump(),
    )
