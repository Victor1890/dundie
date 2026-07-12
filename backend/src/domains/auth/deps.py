"""FastAPI dependencies for auth — WS-specific (cookie auth lives in service.py)."""

from __future__ import annotations

import logging

import jwt
from fastapi import Query, WebSocket

from config import get_config

logger = logging.getLogger(__name__)


async def verify_ws_token(
    websocket: WebSocket,
    token: str = Query(...),
) -> str:
    """Verify the WS query param token and return user_uuid.

    Raises WebSocket 4401 on failure.
    Will be replaced by cookie-based auth in commit 4.
    """
    config = get_config()
    try:
        payload = jwt.decode(token, config.jwt_secret, algorithms=["HS256"])
        user_uuid = payload.get("sub")
        if not user_uuid:
            await websocket.close(code=4401, reason="missing sub claim")
            raise ValueError("missing sub claim")
    except jwt.InvalidTokenError:
        await websocket.close(code=4401, reason="invalid or expired token")
        raise
    return user_uuid
