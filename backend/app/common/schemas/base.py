"""Common base schemas — error response matching psm shape."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ErrorDetail(BaseModel):
    """Standard error detail — matches psm ErrorResponse shape."""

    code: str = Field(
        ...,
        description="Error code (e.g., UNAUTHENTICATED, VALIDATION_ERROR)",
    )
    message: str = Field(
        ...,
        description="Human-readable error message",
    )
    details: Any = Field(
        default=None,
        description="Additional error details (field errors, reason, etc.)",
    )


class ErrorResponse(BaseModel):
    """Standard error response — matches psm ErrorResponse shape."""

    error: ErrorDetail


def create_error_response(
    code: str,
    message: str,
    details: Any = None,
) -> ErrorResponse:
    """Create a standardized error response."""
    return ErrorResponse(error=ErrorDetail(code=code, message=message, details=details))
