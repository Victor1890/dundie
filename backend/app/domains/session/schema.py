"""Session response schemas."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class SessionResponse(BaseModel):
    """Response for POST /sessions — mirrors psm session creation shape."""

    session_id: str = Field(...)
    status: str = Field("active")

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [{"session_id": "550e8400-e29b-41d4-a716-446655440000", "status": "active"}]
        }
    )
