"""Common security schemes — used for Swagger lock icon + dependency injection."""

from __future__ import annotations

from fastapi.security import APIKeyCookie

auth_cookie_scheme = APIKeyCookie(
    name="auth_token",
    auto_error=False,
    description="JWT authentication cookie set by /auth/login or /auth/register",
)
