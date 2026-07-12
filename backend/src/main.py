"""Voice assistant WebSocket server."""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

import jwt
import numpy as np
import torch
from fastapi import FastAPI, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from config import get_config, get_device, validate_config
from db.database import create_engine, init_db
from domains.auth.jwt import verify_token
from domains.session.manager import SessionConflictError, SessionManager
from domains.session.repository import close_db_session, create_db_session, save_message
from errors import ErrorCode
from models import ErrorMessage, Overloaded

logger = logging.getLogger(__name__)

_config = get_config()
_session_manager: SessionManager | None = None
_engine = None


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Application lifespan handler."""
    global _session_manager, _engine

    warnings = validate_config(_config)
    for w in warnings:
        logger.warning(w)

    device = get_device() if _config.stt.device == "auto" else _config.stt.device
    logger.info(f"Starting voice assistant on device: {device}")
    logger.info(f"Config: host={_config.host}, port={_config.port}")

    _engine = create_engine(_config.db_path)
    await init_db(_engine)

    _session_manager = SessionManager(_config)

    yield

    logger.info("Shutting down voice assistant")
    if _session_manager:
        for session_id, handler, close_cb in _session_manager.active_sessions():
            try:
                await handler.interrupt()
            except Exception:
                pass
            try:
                await handler.shutdown()
            except Exception:
                pass
            if close_cb:
                try:
                    await close_cb()
                except Exception:
                    pass
    _session_manager = None
    if _engine:
        await _engine.dispose()
        _engine = None


app = FastAPI(
    title="Voice Assistant API",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_config.cors_origins,
    allow_credentials=_config.cors_origins != ["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


from api.routes import private_router, public_router  # noqa: E402

app.include_router(public_router)
app.include_router(private_router)


@app.websocket("/ws/transcriptions/{session_id}")
async def ws_endpoint_transcription(websocket: WebSocket, session_id: str, token: str = Query(...)):
    await websocket.accept()

    # Verify JWT token from query param
    try:
        user_uuid = verify_token(token, _config.jwt_secret)
    except jwt.InvalidTokenError:
        await websocket.close(code=4401, reason="invalid or expired token")
        return

    logger.info(f"[{session_id}] Client connected (user={user_uuid[:8]}...)")

    # Create DB session row (fire-and-forget)
    session_db_id = await create_db_session(session_id, user_uuid)

    async def close_ws():
        try:
            await websocket.close()
        except Exception:
            pass

    try:
        session_handler = _session_manager.create(
            session_id,
            user_uuid=user_uuid,
            session_db_id=session_db_id,
            save_message=save_message,
            close_callback=close_ws,
        )
    except SessionConflictError:
        logger.warning(f"[{session_id}] Rejected: session already active")
        await websocket.close(code=4409, reason="Session already active")
        return

    semaphore = asyncio.Semaphore(2)
    dropped_chunks = 0

    async def send(message: dict):
        await websocket.send_json(message)

    async def send_audio(data: bytes):
        await websocket.send_bytes(data)

    session_handler.set_handle_tts(send)
    session_handler.set_handle_audio(send_audio)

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
                    await session_handler.handle_audio(audio)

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
        _session_manager.remove(session_id)
        await session_handler.shutdown()
        if session_db_id is not None:
            asyncio.create_task(close_db_session(session_db_id))
        try:
            await websocket.close()
        except Exception:
            pass


@app.get("/health")
async def health():
    """Health check endpoint."""
    return {"status": "ok", "device": get_device()}
