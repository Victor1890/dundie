"""Tests for error handlers — global exception handler + error schema shape."""

from __future__ import annotations

from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field

from common.schemas.base import ErrorDetail, ErrorResponse, create_error_response

# ---------------------------------------------------------------------------
# Schema unit tests
# ---------------------------------------------------------------------------


def test_error_detail_fields():
    """ErrorDetail holds code, message, details."""
    d = ErrorDetail(code="UNAUTHENTICATED", message="Not authenticated.", details=None)
    assert d.code == "UNAUTHENTICATED"
    assert d.details is None


def test_error_response_shape():
    """ErrorResponse wraps ErrorDetail under `error` key."""
    resp = ErrorResponse(error=ErrorDetail(code="BAD_REQUEST", message="Bad request."))
    dumped = resp.model_dump()
    assert dumped == {
        "error": {
            "code": "BAD_REQUEST",
            "message": "Bad request.",
            "details": None,
        }
    }


def test_create_error_response():
    """create_error_response convenience function."""
    resp = create_error_response("CONFLICT", "Duplicate.", details="email taken")
    assert resp.error.code == "CONFLICT"
    assert resp.error.details == "email taken"


# ---------------------------------------------------------------------------
# HTTP handler tests — via TestClient against a minimal FastAPI app
# ---------------------------------------------------------------------------


def _make_test_app() -> FastAPI:
    """Build a tiny FastAPI app with exception handlers registered."""
    from common.exceptions import register_exception_handlers

    app = FastAPI()
    register_exception_handlers(app)

    @app.get("/http-error")
    def raise_http_error():
        raise HTTPException(401, "missing auth_token cookie")

    @app.get("/http-error-409")
    def raise_conflict():
        raise HTTPException(409, "email already registered")

    @app.get("/validation-error")
    def raise_validation():
        class Dummy(BaseModel):
            email: str = Field(..., min_length=5)

        raise RequestValidationError(
            [
                {
                    "type": "value_error",
                    "loc": ("body", "email"),
                    "msg": "value is not a valid email address",
                    "input": "bad",
                }
            ]
        )

    @app.get("/generic-error")
    def raise_generic():
        raise RuntimeError("something broke")

    return app


def _get_test_client() -> TestClient:
    return TestClient(_make_test_app(), raise_server_exceptions=False)


def test_http_401_returns_error_response():
    """HTTPException(401) → ErrorResponse with UNAUTHENTICATED code."""
    client = _get_test_client()
    resp = client.get("/http-error")
    assert resp.status_code == 401
    body = resp.json()
    assert body["error"]["code"] == "UNAUTHENTICATED"
    assert body["error"]["details"] is None


def test_http_409_preserves_detail():
    """HTTPException(409, 'email already registered') → details field has it."""
    client = _get_test_client()
    resp = client.get("/http-error-409")
    assert resp.status_code == 409
    body = resp.json()
    assert body["error"]["code"] == "CONFLICT"
    assert body["error"]["details"] == "email already registered"


def test_validation_error_returns_field_errors():
    """RequestValidationError → VALIDATION_ERROR with field-level details."""
    client = _get_test_client()
    resp = client.get("/validation-error")
    assert resp.status_code == 400
    body = resp.json()
    assert body["error"]["code"] == "VALIDATION_ERROR"
    assert "email" in body["error"]["details"]


def test_generic_error_returns_500():
    """Unhandled Exception → INTERNAL_SERVER_ERROR, no details in non-DEBUG."""
    client = _get_test_client()
    resp = client.get("/generic-error")
    assert resp.status_code == 500
    body = resp.json()
    assert body["error"]["code"] == "INTERNAL_SERVER_ERROR"
    assert body["error"]["details"] is None
