"""Voice assistant API server."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from common.exceptions import register_exception_handlers
from common.openapi import custom_openapi
from common.swagger.responses import COMMON_GET_ERROR_RESPONSES
from config import get_config, get_device, validate_config
from db.database import create_engine, init_db
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse

logger = logging.getLogger(__name__)

_config = get_config()
_engine = None


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Application lifespan handler."""
    global _engine

    warnings = validate_config(_config)
    for w in warnings:
        logger.warning(w)

    device = get_device() if _config.stt.device == "auto" else _config.stt.device
    logger.info(f"Starting voice assistant on device: {device}")
    logger.info(f"Config: host={_config.host}, port={_config.port}")

    _engine = create_engine(_config.db_path)
    await init_db(_engine)
    # SessionManager: lazy-initialized by get_session_manager() in domains/session/service.py

    yield

    logger.info("Shutting down voice assistant")
    from domains.session.service import get_session_manager_if_exists

    manager = get_session_manager_if_exists()
    if manager is not None:
        for session_id, handler, close_cb in manager.active_sessions():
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
    if _engine:
        await _engine.dispose()
        _engine = None


app = FastAPI(
    title="Voice Assistant API",
    description=(
        "Real-time voice assistant backend — "
        "browser mic → Silero VAD → Faster-Whisper STT → LLM → TTS, "
        "streamed over WebSocket."
    ),
    version="0.1.0",
    docs_url="/docs",
    openapi_url="/openapi.json",
    lifespan=lifespan,
    responses={**COMMON_GET_ERROR_RESPONSES},
)

register_exception_handlers(app)
app.openapi = lambda: custom_openapi(app)  # type: ignore[method-assign]

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)


from api.routes import private_router, public_router  # noqa: E402
from domains.session.router import router as session_router  # noqa: E402

app.include_router(public_router)
app.include_router(private_router)
app.include_router(session_router)


@app.get("/", include_in_schema=False)
def redirect_to_docs() -> RedirectResponse:
    """Redirect root to Swagger UI."""
    return RedirectResponse(url="/docs", status_code=301)


@app.get(
    "/health",
    tags=["Health"],
    responses={
        200: {
            "description": "Service is healthy",
            "content": {"application/json": {"example": {"status": "ok", "device": "cuda"}}},
        }
    },
)
async def health():
    """Health check endpoint."""
    return {"status": "ok", "device": get_device()}


@app.get(
    "/api/version",
    tags=["Version"],
    responses={
        200: {
            "description": "API version",
            "content": {"application/json": {"example": {"version": "0.1.0"}}},
        }
    },
)
async def version() -> dict[str, str]:
    """Return API version."""
    return {"version": app.version}
