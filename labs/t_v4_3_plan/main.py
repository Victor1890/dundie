"""Voice assistant WebSocket server."""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

from config import AppConfig, get_device, validate_config
from session import SessionHandler

try:
    from fastapi import FastAPI, WebSocket, WebSocketDisconnect
    from fastapi.middleware.cors import CORSMiddleware
except ImportError:
    FastAPI = None  # type: ignore[assignment,misc]
    WebSocket = None  # type: ignore[assignment,misc]
    WebSocketDisconnect = None  # type: ignore[assignment,misc]
    CORSMiddleware = None  # type: ignore[assignment,misc]

logger = logging.getLogger(__name__)

# Global config
_config = AppConfig()


def create_app() -> FastAPI:
    """Create FastAPI application."""
    if FastAPI is None:
        raise ImportError("fastapi is required. Install with: pip install fastapi")

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        """Application lifespan handler."""
        # Startup
        warnings = validate_config(_config)
        for w in warnings:
            logger.warning(w)

        device = (
            get_device() if _config.stt.device == "auto" else _config.stt.device
        )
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
            },
        }

    @app.websocket("/ws")
    async def websocket_endpoint(websocket: WebSocket) -> None:
        """WebSocket endpoint for voice assistant.

        Protocol:
        - Client sends: binary float32 audio (24kHz, mono)
        - Server sends: JSON {"type": "transcription", "text": "..."}
        - Server sends: JSON {"type": "response", "text": "..."}
        - Server sends: JSON {"type": "error", "message": "..."}
        """
        await websocket.accept()
        session_id = id(websocket)
        logger.info(f"[{session_id}] Client connected")

        async def send(message: dict) -> None:
            await websocket.send_json(message)

        handler = SessionHandler(_config, send)

        try:
            await handler.initialize()
            logger.info(f"[{session_id}] Session initialized")

            while True:
                data = await websocket.receive_bytes()

                # Convert bytes to tensor
                import torch

                audio = torch.frombuffer(data, dtype=torch.float32)

                # Process in background to avoid blocking
                asyncio.create_task(handler.handle_audio(audio))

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

    return app


# Create app instance for uvicorn
app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host=_config.host,
        port=_config.port,
        log_level="info",
    )
