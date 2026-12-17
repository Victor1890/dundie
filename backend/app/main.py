"""Voice assistant API server."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from call.router import router as call_router
from config import get_config
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from health.router import router as health_router

logger = logging.getLogger(__name__)

_config = get_config()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Application lifespan handler."""
    logger.info("Starting voice assistant")
    logger.info(f"Config: host={_config.host}, port={_config.port}")

    yield

    logger.info("Shutting down voice assistant")


app = FastAPI(
    title="Voice Assistant API",
    description=(
        "Real-time voice assistant backend — "
        "browser mic → WebSocket relay → PersonaPlex model server, "
        "streamed back over WebSocket."
    ),
    version="0.1.0",
    docs_url="/docs",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

app.include_router(call_router)
app.include_router(health_router)


@app.get("/", include_in_schema=False)
def redirect_to_docs() -> RedirectResponse:
    """Redirect root to Swagger UI."""
    return RedirectResponse(url="/docs", status_code=301)
