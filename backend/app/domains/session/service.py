"""Session service + SessionManager lazy singleton."""

from __future__ import annotations

import logging
import uuid

from config import get_config
from domains.session.manager import SessionManager
from domains.session.repository import create_db_session, save_message
from pydantic import BaseModel, ConfigDict, Field

logger = logging.getLogger(__name__)


class SessionResponse(BaseModel):
    """Response for POST /sessions — mirrors psm session creation shape."""

    session_id: str = Field(...)
    status: str = Field("active")

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [{"session_id": "550e8400-e29b-41d4-a716-446655440000", "status": "active"}]
        }
    )


_session_manager: SessionManager | None = None


def get_session_manager() -> SessionManager:
    """Lazy singleton — created on first POST /sessions or WS connect."""
    global _session_manager
    if _session_manager is None:
        _session_manager = SessionManager(get_config())
        logger.info("SessionManager initialized (lazy)")
    return _session_manager


def get_session_manager_if_exists() -> SessionManager | None:
    """For lifespan shutdown — returns None if never created."""
    return _session_manager


async def create_session() -> SessionResponse:
    """Create a new session.

    Generates session UUID, creates DB row, registers pipeline in SessionManager.
    Pipeline builds lazily when WS endpoint sets callbacks.
    """
    manager = get_session_manager()

    session_uuid = str(uuid.uuid4())
    session_db_id = await create_db_session(session_uuid)

    manager.register(
        session_uuid,
        session_db_id=session_db_id,
        save_message=save_message,
    )

    logger.info(f"[{session_uuid}] Session created")
    return SessionResponse(session_id=session_uuid, status="active")
