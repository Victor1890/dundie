"""FastAPI dependencies for auth — WS-specific (cookie auth lives in service.py)."""

from __future__ import annotations

import logging

import jwt
from fastapi import WebSocket

from config import get_config

logger = logging.getLogger(__name__)


async def verify_ws_cookie(websocket: WebSocket) -> str:
    """Verify auth via auth_token cookie and return user_uuid.

    Raises WebSocket 4401 on failure.
    """
    config = get_config()
    token = websocket.cookies.get("auth_token")
    if not token:
        await websocket.close(code=4401, reason="missing auth_token cookie")
        raise ValueError("missing auth_token cookie")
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
