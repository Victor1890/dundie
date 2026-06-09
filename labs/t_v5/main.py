"""Voice assistant WebSocket server."""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

import torch
import numpy as np
from config import AppConfig, get_device, validate_config
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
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


@app.get("/health")
async def health():
    """Health check endpoint."""
    return {"status": "ok", "device": get_device()}


@app.get("/stats")
async def stats():
    """Server stats endpoint."""
    return {
        "status": "ok",
        "config": {
            "vad_threshold": _config.vad.threshold,
            "stt_model": _config.stt.model_size,
            "llm_model": _config.llm.model_id,
            "tts_model": _config.tts.model_id,
        },
    }


@app.websocket("/ws/transcriptions/{session_id}")
async def ws_endpoint_transcription(websocket: WebSocket, session_id: str) -> None:
    """WebSocket endpoint for voice assistant.

    Protocol:
    - Client sends: binary float32 audio (24kHz, mono)
    - Server sends: JSON {"type": "transcription", "text": "..."}
    - Server sends: JSON {"type": "response_chunk", "text": "...", "done": false}
    - Server sends: JSON {"type": "response", "text": "...", "done": true}
    - Server sends: JSON {"type": "tts_start"}
    - Server sends: binary float32 audio chunks (24kHz, mono)
    - Server sends: JSON {"type": "tts_end"}
    - Server sends: JSON {"type": "interrupted"}
    - Server sends: JSON {"type": "error", "message": "..."}
    """
    await websocket.accept()
    logger.info(f"[{session_id}] Client connected")

    semaphore = asyncio.Semaphore(2)
    dropped_chunks = 0

    async def send(message: dict) -> None:
        await websocket.send_json(message)

    async def send_audio(data: bytes) -> None:
        await websocket.send_bytes(data)

    handler = SessionHandler(_config, send, send_audio)

    try:
        logger.info(f"[{session_id}] Session initialized")

        while True:
            data = await websocket.receive_bytes()

            audio = torch.from_numpy(np.frombuffer(data, dtype=np.float32).copy())

            if semaphore.locked():
                dropped_chunks += 1
                if dropped_chunks % 10 == 1:
                    logger.warning(f"[{session_id}] Dropping audio chunks ({dropped_chunks} total)")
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
            await websocket.send_json({"type": "error", "message": str(e)})
        except Exception:
            pass

    finally:
        await handler.shutdown()
        try:
            await websocket.close()
        except Exception:
            pass
