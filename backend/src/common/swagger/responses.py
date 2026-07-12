"""Standard swagger error responses — mirrors psm common/swagger/responses.py."""

from __future__ import annotations

from typing import Any

# ---------------------------------------------------------------------------
# Individual error response dicts — reusable across endpoint `responses=`
# ---------------------------------------------------------------------------

VALIDATION_ERROR_RESPONSE: dict[int, dict[str, Any]] = {
    400: {
        "model": {
            "error": {
                "code": "VALIDATION_ERROR",
                "message": "Some fields are invalid.",
                "details": {"email": "value is not a valid email address"},
            }
        },
        "description": "Validation error — one or more fields are invalid",
    }
}

UNAUTHENTICATED_RESPONSE: dict[int, dict[str, Any]] = {
    401: {
        "model": {
            "error": {
                "code": "UNAUTHENTICATED",
                "message": "User is not authenticated.",
                "details": None,
            }
        },
        "description": "Unauthenticated — missing or invalid auth_token cookie",
    }
}

RATE_LIMITED_RESPONSE: dict[int, dict[str, Any]] = {
    429: {
        "model": {
            "error": {
                "code": "RATE_LIMITED",
                "message": "Too many requests.",
                "details": None,
            }
        },
        "description": "Rate limited — too many requests",
    }
}

INTERNAL_SERVER_ERROR_RESPONSE: dict[int, dict[str, Any]] = {
    500: {
        "model": {
            "error": {
                "code": "INTERNAL_SERVER_ERROR",
                "message": "Internal server error.",
                "details": None,
            }
        },
        "description": "Internal server error",
    }
}

# ---------------------------------------------------------------------------
# Combined response sets — used as default `responses=` on routers
# ---------------------------------------------------------------------------

COMMON_ERROR_RESPONSES: dict[int, dict[str, Any]] = {
    **VALIDATION_ERROR_RESPONSE,
    **UNAUTHENTICATED_RESPONSE,
    **RATE_LIMITED_RESPONSE,
    **INTERNAL_SERVER_ERROR_RESPONSE,
}

COMMON_GET_ERROR_RESPONSES: dict[int, dict[str, Any]] = {
    **UNAUTHENTICATED_RESPONSE,
    **RATE_LIMITED_RESPONSE,
    **INTERNAL_SERVER_ERROR_RESPONSE,
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def create_not_found_response(resource_name: str) -> dict[int, dict[str, Any]]:
    """Create a 404 response dict for a named resource."""
    return {
        404: {
            "model": {
                "error": {
                    "code": "NOT_FOUND",
                    "message": f"{resource_name} not found.",
                    "details": None,
                }
            },
            "description": f"{resource_name} not found",
        }
    }
