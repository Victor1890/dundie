"""Manages per-connection SessionHandler instances."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Awaitable, Callable

if TYPE_CHECKING:
    from config import AppConfig
    from session import SessionHandler

logger = logging.getLogger(__name__)


class SessionConflictError(Exception):
    """Raised when a session_id is already actively connected."""


@dataclass
class ManagedSession:
    """A session handler paired with its close callback."""

    handler: SessionHandler
    close_callback: Callable[[], Awaitable[None]] | None = None


class SessionManager:
    """Owns the per-session handler dict.

    Each WebSocket connection gets its own SessionHandler via ``create()``.
    Handlers are keyed by ``session_id`` and removed on disconnect via
    ``remove()``.
    """

    def __init__(self, config: AppConfig) -> None:
        self._config = config
        self._sessions: dict[str, ManagedSession] = {}

    def create(
        self,
        session_id: str,
        close_callback: Callable[[], Awaitable[None]] | None = None,
    ) -> SessionHandler:
        """Create a fresh SessionHandler for *session_id* and register it.

        Raises ``SessionConflictError`` if *session_id* is already active.
        """
        if session_id in self._sessions:
            raise SessionConflictError(session_id)

        from session import SessionHandler  # avoid circular import at module level

        handler = SessionHandler(self._config)
        self._sessions[session_id] = ManagedSession(
            handler=handler, close_callback=close_callback
        )
        logger.info(f"[{session_id}] Handler created (active: {self.active_count})")
        return handler

    def get(self, session_id: str) -> SessionHandler | None:
        session = self._sessions.get(session_id)
        return session.handler if session else None

    def remove(self, session_id: str) -> None:
        self._sessions.pop(session_id, None)
        logger.info(f"[{session_id}] Handler removed (active: {self.active_count})")

    def active_sessions(
        self,
    ) -> list[tuple[str, SessionHandler, Callable[[], Awaitable[None]] | None]]:
        """Return (session_id, handler, close_callback) for all active sessions."""
        return [
            (sid, s.handler, s.close_callback)
            for sid, s in self._sessions.items()
        ]

    @property
    def active_count(self) -> int:
        return len(self._sessions)
