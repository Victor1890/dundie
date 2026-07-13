"""JWT token creation and verification."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import jwt

_TOKEN_EXPIRY = timedelta(hours=24)


def create_jwt(user_uuid: str, secret: str) -> str:
    """Create a signed JWT with user_uuid claim."""
    payload = {
        "sub": user_uuid,
        "exp": datetime.now(timezone.utc) + _TOKEN_EXPIRY,
    }
    return jwt.encode(payload, secret, algorithm="HS256")


def verify_token(token: str, secret: str) -> str:
    """Verify a JWT and return the user_uuid claim.

    Raises jwt.InvalidTokenError on any failure.
    """
    payload = jwt.decode(token, secret, algorithms=["HS256"])
    sub = payload.get("sub")
    if not sub:
        raise jwt.InvalidTokenError("missing 'sub' claim")
    return sub
