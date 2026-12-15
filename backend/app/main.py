"""Voice assistant API server."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from common.exceptions import register_exception_handlers
from common.openapi import custom_openapi
from common.swagger.responses import COMMON_GET_ERROR_RESPONSES
from config import get_config, get_device, validate_config
from core.duplex import probe_model_server
from db.database import Database, create_engine, init_db
from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse

logger = logging.getLogger(__name__)

_config = get_config()
_db: Database | None = None


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Application lifespan handler."""
    global _db

    warnings = validate_config(_config)
    for w in warnings:
        logger.warning(w)

    device = get_device() if _config.stt.device == "auto" else _config.stt.device
    logger.info(f"Starting voice assistant on device: {device}")
    logger.info(f"Config: host={_config.host}, port={_config.port}")

    _db = create_engine(_config.db_path)
    await init_db(_db)
    # SessionManager: lazy-initialized by get_session_manager() in domains/session/service.py

    yield

    logger.info("Shutting down voice assistant")
    from domains.session.service import get_session_manager_if_exists

    manager = get_session_manager_if_exists()
    if manager is not None:
        for session_id, pipeline, close_cb in manager.active_sessions():
            try:
                await pipeline.interrupt()
            except Exception:
                pass
            try:
                await pipeline.shutdown()
            except Exception:
                pass
            if close_cb:
                try:
                    await close_cb()
                except Exception:
                    pass
    if _db:
        await _db.engine.dispose()
        _db = None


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


from domains.session.router import call_active, ws_router  # noqa: E402
from domains.session.router import route as session_route  # noqa: E402

api_router = APIRouter(prefix="/api", tags=["api"])
api_router.include_router(session_route)

app.include_router(api_router)
app.include_router(ws_router)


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
            "content": {"application/json": {"example": {"status": "ok", "model_server": "up"}}},
        }
    },
)
async def health():
    """Health check: the model server is `up`, `busy` or `down`. Never imports PyTorch."""
    # A call in this process already holds the model server; do not probe it.
    model_server = "busy" if call_active() else await probe_model_server(_config.duplex)
    return {"status": "ok" if model_server != "down" else "degraded", "model_server": model_server}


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
