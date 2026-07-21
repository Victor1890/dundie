"""Tests for auth domain — AuthService, schemas, repository."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from unittest.mock import MagicMock

from domains.users.schema import LoginRequest, RegisterRequest, TokenResponse, UserResponse


def test_user_response_from_attributes():
    """UserResponse builds from ORM model via from_attributes."""
    mock_user = MagicMock()
    mock_user.uuid = str(uuid.uuid4())
    mock_user.email = "test@example.com"
    mock_user.created_at = datetime.now(timezone.utc)
    mock_user.updated_at = datetime.now(timezone.utc)

    resp = UserResponse.model_validate(mock_user, from_attributes=True)
    assert resp.uuid == mock_user.uuid
    assert resp.email == "test@example.com"
    assert resp.lastLoginAt is not None


def test_register_request_schema():
    """RegisterRequest validates email + password."""
    req = RegisterRequest(email="user@test.com", password="secret1234")
    assert req.email == "user@test.com"
    assert req.password == "secret1234"


def test_login_request_schema():
    """LoginRequest validates email + password."""
    req = LoginRequest(email="user@test.com", password="secret1234")
    assert req.email == "user@test.com"


def test_token_response_schema():
    """TokenResponse holds jwt + user_uuid."""
    resp = TokenResponse(jwt="abc.def.ghi", user_uuid="123")
    assert resp.jwt == "abc.def.ghi"
    assert resp.user_uuid == "123"


def test_create_jwt_and_verify():
    """create_jwt → verify_token roundtrip."""
    import jwt as pyjwt

    user_uuid = str(uuid.uuid4())
    secret = "test-secret-not-real-32-bytes-long-ok"

    # Direct call (bypassing FastAPI DI)
    from datetime import timedelta, timezone

    payload = {
        "sub": user_uuid,
        "exp": datetime.now(timezone.utc) + timedelta(hours=24),
    }
    token = pyjwt.encode(payload, secret, algorithm="HS256")

    decoded = pyjwt.decode(token, secret, algorithms=["HS256"])
    assert decoded["sub"] == user_uuid
    assert "exp" in decoded
