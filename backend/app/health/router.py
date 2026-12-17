"""GET /health."""

from __future__ import annotations

from call.relay import probe_model_server
from call.router import call_active
from config import get_config
from fastapi import APIRouter

router = APIRouter()


@router.get("/health", tags=["Health"])
async def health():
    """Health check: the model server is `up`, `busy` or `down`. Never imports PyTorch."""
    # A call in this process already holds the model server; do not probe it.
    model_server = "busy" if call_active() else await probe_model_server(get_config().duplex)
    return {"status": "ok" if model_server != "down" else "degraded", "model_server": model_server}
