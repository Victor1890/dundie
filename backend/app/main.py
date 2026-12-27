"""Voice assistant API server."""

from __future__ import annotations

from call.router import router as call_router
from fastapi import FastAPI
from health.router import router as health_router

app = FastAPI(
    title="Voice Assistant API",
    description=(
        "Real-time voice assistant backend — "
        "browser mic → WebSocket relay → PersonaPlex model server, "
        "streamed back over WebSocket."
    ),
)

app.include_router(call_router)
app.include_router(health_router)
