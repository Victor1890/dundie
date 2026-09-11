"""Session domain router — REST POST /sessions + WS /ws/transcriptions."""

from __future__ import annotations

import asyncio
import logging
import time

import numpy as np
import torch
from common.swagger.responses import COMMON_GET_ERROR_RESPONSES
from domains.session.service import SessionResponse, get_session_manager
from domains.session.service import create_session as create_session_service
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from models import ErrorCode, ErrorMessage, Overloaded, SessionReady

logger = logging.getLogger(__name__)

# REST routes — included in api_router (api/routes.py)
route = APIRouter(prefix="/sessions", tags=["session"])

# WS routes — mounted directly in main.py
ws_router = APIRouter()


@route.post(
    "",
    response_model=SessionResponse,
    summary="Create a new session",
    description=(
        "Create a new session. Returns session_id to use when connecting to /ws/transcriptions."
    ),
    responses={
        **COMMON_GET_ERROR_RESPONSES,
    },
)
async def create_session() -> SessionResponse:
    """Create a new session.

    Returns the session_id to use when connecting to /ws/transcriptions.
    """
    return await create_session_service()


@ws_router.websocket("/ws/transcriptions")
async def ws_endpoint_transcription(websocket: WebSocket):
    await websocket.accept()

    # Get session_id from query param
    session_id = websocket.query_params.get("session_id")
    if not session_id:
        await websocket.close(code=4400, reason="missing session_id query param")
        return

    manager = get_session_manager()
    print(f"[{session_id}] Client connected")

    # Set callbacks — engines build here
    ws_connect_time = time.perf_counter()
    semaphore = asyncio.Semaphore(2)
    dropped_chunks = 0

    async def send(message: dict):
        await websocket.send_json(message)

    async def send_audio(data: bytes):
        await websocket.send_bytes(data)

    try:
        print(f"[{session_id}] Connecting to session manager...")
        pipeline = manager.connect(
            session_id,
            on_message=send,
            on_audio=send_audio
        )
    except Exception as e:
        logger.error(f"[{session_id}] Pipeline build failed: {e}", exc_info=True)
        await websocket.close(code=4404, reason=str(e))
        return

    # Send SessionReady
    ready_latency_ms = (time.perf_counter() - ws_connect_time) * 1000
    ready_msg = SessionReady(session_id=session_id,
                             latency_ms=ready_latency_ms)
    await websocket.send_json(ready_msg.model_dump())

    try:
        logger.info(
            f"[{session_id}] Session initialized, waiting for audio...")

        while True:
            data = await websocket.receive_bytes()
            audio = torch.from_numpy(
                np.frombuffer(data, dtype=np.float32).copy())
            logger.debug(
                f"[{session_id}] Received {len(data)} bytes ({len(audio)} samples)")

            if semaphore.locked():
                dropped_chunks += 1
                if dropped_chunks % 10 == 1:
                    logger.warning(
                        f"[{session_id}] Dropping audio chunks ({dropped_chunks} total)")
                try:
                    overloaded_latency_ms = (
                        time.perf_counter() - ws_connect_time) * 1000
                    overloaded_msg = Overloaded(
                        latency_ms=overloaded_latency_ms)
                    await websocket.send_json(overloaded_msg.model_dump())
                except Exception:
                    pass
                continue

            async def limited_handle(audio_chunk: torch.Tensor = audio):
                async with semaphore:
                    await pipeline.process_audio(audio_chunk)

            asyncio.create_task(limited_handle())

    except WebSocketDisconnect:
        logger.info(f"[{session_id}] Client disconnected")

    except Exception as e:
        logger.error(f"[{session_id}] Error: {e}")
        try:
            error_latency_ms = (time.perf_counter() - ws_connect_time) * 1000
            await websocket.send_json(
                ErrorMessage(
                    code=ErrorCode.INTERNAL_ERROR,
                    message=str(e),
                    retryable=False,
                    latency_ms=error_latency_ms,
                ).model_dump()
            )
        except Exception:
            pass

    finally:
        manager.remove(session_id)
        await pipeline.shutdown()
        try:
            await websocket.close()
        except Exception:
            pass
