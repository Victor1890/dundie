"""Voice assistant WebSocket server."""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

import numpy as np
import torch
from config import AppConfig, get_device, validate_config
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.exceptions import HTTPException
from fastapi.middleware.cors import CORSMiddleware
from session import SessionHandler

logger = logging.getLogger(__name__)

# Global config
_config = AppConfig()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Application lifespan handler."""
    # Startup
    warnings = validate_config(_config)
    for w in warnings:
        logger.warning(w)

    device = get_device() if _config.stt.device == "auto" else _config.stt.device
    logger.info(f"Starting voice assistant on device: {device}")
    logger.info(f"Config: host={_config.host}, port={_config.port}")

    yield

    # Shutdown
    logger.info("Shutting down voice assistant")


app = FastAPI(
    title="Voice Assistant API",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


_handlers: dict[str, SessionHandler] = {}


@app.post("/new_session")
async def create_session(payload: dict):
    session_id = payload.get("session_id")
    if not session_id:
        raise HTTPException(status_code=400, detail="session_id is required")

    if session_id in _handlers:
        return {"session_id": session_id}

    _handlers[session_id] = SessionHandler(_config)

    return {"session_id": session_id}


@app.websocket("/ws/transcriptions/{session_id}")
async def ws_endpoint_transcription(websocket: WebSocket, session_id: str):
    await websocket.accept()
    logger.info(f"[{session_id}] Client connected")

    if session_id not in _handlers:
        raise HTTPException(status_code=404, detail="session_id not found")

    session_handler = _handlers[session_id]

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
                    logger.warning(
                        f"[{session_id}] Dropping audio chunks ({dropped_chunks} total)"
                    )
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
            await websocket.send_json({"type": "error", "message": str(e)})
        except Exception:
            pass

    finally:
        _handlers.pop(session_id, None)
        await session_handler.shutdown()
        try:
            await websocket.close()
        except Exception:
            pass


@app.get("/health")
async def health():
    """Health check endpoint."""
    return {"status": "ok", "device": get_device()}
