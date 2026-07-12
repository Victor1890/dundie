"""Session service + SessionManager lazy singleton."""

from __future__ import annotations

import logging
import uuid

from fastapi import HTTPException

from config import get_config
from domains.session.manager import SessionManager
from domains.session.repository import create_db_session, save_message
from domains.session.schema import SessionResponse

logger = logging.getLogger(__name__)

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


class SessionService:
    @staticmethod
    async def create_session(user_uuid: str) -> SessionResponse:
        """Create a new session for the given user.

        One-session-per-user lock: raises 409 if user already has active session.
        Generates session UUID, creates DB row, registers handler in SessionManager.
        Pipeline builds lazily when WS endpoint sets callbacks.
        """
        manager = get_session_manager()

        if manager.get_active_by_user(user_uuid) is not None:
            raise HTTPException(409, "user already has active session")

        session_uuid = str(uuid.uuid4())
        session_db_id = await create_db_session(session_uuid, user_uuid)

        manager.create(
            session_uuid,
            user_uuid=user_uuid,
            session_db_id=session_db_id,
            save_message=save_message,
        )

        logger.info(f"[{session_uuid}] Session created for user {user_uuid[:8]}...")
        return SessionResponse(session_id=session_uuid, status="active")
