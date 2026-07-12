"""Session domain router — REST POST /sessions + WS /ws/transcriptions."""

from __future__ import annotations

import asyncio
import logging

import numpy as np
import torch
from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect

from common.schemas.base import ErrorResponse
from common.swagger.responses import COMMON_GET_ERROR_RESPONSES
from config import get_config
from db.models import User
from domains.auth.jwt import verify_token
from domains.auth.service import AuthService
from domains.session.repository import close_db_session
from domains.session.schema import SessionResponse
from domains.session.service import SessionService, get_session_manager
from errors import ErrorCode
from models import ErrorMessage, Overloaded, SessionReady

logger = logging.getLogger(__name__)

# REST routes — included in private_router (api/routes.py)
private_route = APIRouter(prefix="/sessions", tags=["session"])

# WS routes — mounted directly in main.py
router = APIRouter()


@private_route.post(
    "",
    response_model=SessionResponse,
    summary="Create a new session",
    description=(
        "Create a session for the authenticated user. "
        "Returns session_id to use when connecting to /ws/transcriptions. "
        "One session per user — 409 if user already has an active session."
    ),
    responses={
        **COMMON_GET_ERROR_RESPONSES,
        409: {
            "model": ErrorResponse,
            "description": "User already has an active session",
            "content": {
                "application/json": {
                    "example": {
                        "error": {
                            "code": "CONFLICT",
                            "message": "Request conflict.",
                            "details": "user already has an active session",
                        }
                    }
                }
            },
        },
    },
)
async def create_session(user: User = Depends(AuthService.get_user_logged)) -> SessionResponse:
    """Create a new session for the authenticated user.

    Returns the session_id to use when connecting to /ws/transcriptions.
    One session per user — 409 if user already has an active session.
    """
    return await SessionService.create_session(user.uuid)


@router.websocket("/ws/transcriptions")
async def ws_endpoint_transcription(websocket: WebSocket):
    await websocket.accept()

    config = get_config()

    # 1. Cookie auth
    token = websocket.cookies.get("auth_token")
    if not token:
        await websocket.close(code=4401, reason="missing auth_token cookie")
        return

    try:
        user_uuid = verify_token(token, config.jwt_secret)
    except Exception:
        await websocket.close(code=4401, reason="invalid or expired token")
        return

    # 2. Find session for this user — must exist (POST /sessions first)
    manager = get_session_manager()
    session_id = manager.get_active_by_user(user_uuid)
    if session_id is None:
        await websocket.close(code=4404, reason="no active session, POST /api/v1/sessions first")
        return

    handler = manager.get(session_id)
    if handler is None:
        await websocket.close(code=4404, reason="session not found")
        return

    logger.info(f"[{session_id}] Client connected (user={user_uuid[:8]}...)")

    # 3. Set callbacks — pipeline builds here
    semaphore = asyncio.Semaphore(2)
    dropped_chunks = 0

    async def send(message: dict):
        await websocket.send_json(message)

    async def send_audio(data: bytes):
        await websocket.send_bytes(data)

    handler.set_handle_tts(send)
    handler.set_handle_audio(send_audio)

    # 4. Send SessionReady
    await websocket.send_json(SessionReady(session_id=session_id).model_dump())

    try:
        logger.info(f"[{session_id}] Session initialized")

        while True:
            data = await websocket.receive_bytes()
            audio = torch.from_numpy(np.frombuffer(data, dtype=np.float32).copy())

            if semaphore.locked():
                dropped_chunks += 1
                if dropped_chunks % 10 == 1:
                    logger.warning(f"[{session_id}] Dropping audio chunks ({dropped_chunks} total)")
                try:
                    await websocket.send_json(Overloaded().model_dump())
                except Exception:
                    pass
                continue

            async def limited_handle():
                async with semaphore:
                    await handler.handle_audio(audio)

            asyncio.create_task(limited_handle())

    except WebSocketDisconnect:
        logger.info(f"[{session_id}] Client disconnected")

    except Exception as e:
        logger.error(f"[{session_id}] Error: {e}")
        try:
            await websocket.send_json(
                ErrorMessage(
                    code=ErrorCode.INTERNAL_ERROR,
                    message=str(e),
                    retryable=False,
                ).model_dump()
            )
        except Exception:
            pass

    finally:
        manager.remove(session_id)
        await handler.shutdown()
        if handler.session_db_id is not None:
            asyncio.create_task(close_db_session(handler.session_db_id))
        try:
            await websocket.close()
        except Exception:
            pass
