"""Manages per-connection SessionHandler instances."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from config import AppConfig
    from session import SessionHandler

logger = logging.getLogger(__name__)


class SessionManager:
    """Owns the per-session handler dict.

    Each WebSocket connection gets its own SessionHandler via ``create()``.
    Handlers are keyed by ``session_id`` and removed on disconnect via
    ``remove()``.
    """

    def __init__(self, config: AppConfig) -> None:
        self._config = config
        self._handlers: dict[str, SessionHandler] = {}

    def create(self, session_id: str) -> SessionHandler:
        """Create a fresh SessionHandler for *session_id* and register it."""
        from session import SessionHandler  # avoid circular import at module level

        handler = SessionHandler(self._config)
        self._handlers[session_id] = handler
        logger.info(f"[{session_id}] Handler created (active: {self.active_count})")
        return handler

    def get(self, session_id: str) -> SessionHandler | None:
        return self._handlers.get(session_id)

    def remove(self, session_id: str) -> None:
        self._handlers.pop(session_id, None)
        logger.info(f"[{session_id}] Handler removed (active: {self.active_count})")

    @property
    def active_count(self) -> int:
        return len(self._handlers)
