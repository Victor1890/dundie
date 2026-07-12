"""FastAPI dependencies for auth."""

from __future__ import annotations

import logging

import jwt
from fastapi import Query, WebSocket

from auth.jwt import verify_token
from config import get_config

logger = logging.getLogger(__name__)


async def verify_ws_token(
    websocket: WebSocket,
    token: str = Query(...),
) -> str:
    """Verify the WS query param token and return user_uuid.

    Raises WebSocket 4401 on failure.
    """
    config = get_config()
    try:
        user_uuid = verify_token(token, config.jwt_secret)
    except jwt.InvalidTokenError:
        await websocket.close(code=4401, reason="invalid or expired token")
        raise
    return user_uuid
