"""Session response schemas."""

from __future__ import annotations

from pydantic import BaseModel


class SessionResponse(BaseModel):
    """Response for POST /sessions — mirrors psm session creation shape."""

    session_id: str
    status: str
