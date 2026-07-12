"""Manages per-connection SessionHandler instances."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import TYPE_CHECKING, Awaitable, Callable

if TYPE_CHECKING:
    from config import AppConfig
    from domains.session.handler import SaveMessageFn, SessionHandler

logger = logging.getLogger(__name__)


class SessionConflictError(Exception):
    """Raised when a session_id is already actively connected."""


class SessionHijackError(Exception):
    """Raised when a reconnecting client doesn't match the original owner."""


@dataclass
class ManagedSession:
    """A session handler paired with its close callback."""

    handler: SessionHandler
    user_uuid: str | None = None
    close_callback: Callable[[], Awaitable[None]] | None = None


@dataclass
class DisconnectedSession:
    """A session handler in the grace-period pool after disconnect."""

    handler: SessionHandler
    user_uuid: str | None = None
    disconnected_at: float = 0.0


class SessionManager:
    """Owns the per-session handler dict.

    Each WebSocket connection gets its own SessionHandler via ``create()``.
    On disconnect, handlers move to a grace-period pool so a reconnecting
    client can resume within the window.

    One-session-per-user lock: ``get_active_by_user`` returns the active
    session for a user, enabling the WS handler to reject duplicates.
    """

    def __init__(self, config: AppConfig) -> None:
        self._config = config
        self._sessions: dict[str, ManagedSession] = {}
        self._disconnected: dict[str, DisconnectedSession] = {}
        self._user_active: dict[str, str] = {}  # user_uuid → session_id (reverse index)

    def create(
        self,
        session_id: str,
        user_uuid: str | None = None,
        session_db_id: int | None = None,
        save_message: SaveMessageFn | None = None,
        close_callback: Callable[[], Awaitable[None]] | None = None,
    ) -> SessionHandler:
        """Create or reconnect a session handler.

        Three cases:
        1. In disconnected pool + within grace → reattach (if user matches).
        2. In active sessions → reject (SessionConflictError).
        3. Neither → fresh create.

        Raises ``SessionConflictError`` if *session_id* is already active.
        Raises ``SessionHijackError`` if reconnecting user doesn't match original.
        """
        self._evict_expired()

        # Case 1: reconnecting from disconnected pool
        if session_id in self._disconnected:
            disconnected = self._disconnected.pop(session_id)

            # Hijack check: reconnecting user must match original owner
            if (
                user_uuid is not None
                and disconnected.user_uuid is not None
                and user_uuid != disconnected.user_uuid
            ):
                raise SessionHijackError(session_id)

            session = ManagedSession(
                handler=disconnected.handler,
                user_uuid=user_uuid or disconnected.user_uuid,
                close_callback=close_callback,
            )
            self._sessions[session_id] = session
            self._user_active[user_uuid or disconnected.user_uuid] = session_id
            logger.info(f"[{session_id}] Reconnected (active: {self.active_count})")
            return disconnected.handler

        # Case 2: already actively connected → reject
        if session_id in self._sessions:
            raise SessionConflictError(session_id)

        # Case 3: fresh create
        from domains.session.handler import SessionHandler  # avoid circular import

        handler = SessionHandler(
            self._config,
            user_uuid=user_uuid,
            session_db_id=session_db_id,
            save_message=save_message,
        )
        self._sessions[session_id] = ManagedSession(
            handler=handler, user_uuid=user_uuid, close_callback=close_callback
        )
        if user_uuid:
            self._user_active[user_uuid] = session_id
        logger.info(f"[{session_id}] Handler created (active: {self.active_count})")
        return handler

    def get(self, session_id: str) -> SessionHandler | None:
        session = self._sessions.get(session_id)
        return session.handler if session else None

    def get_active_by_user(self, user_uuid: str) -> str | None:
        """Return the active session_id for this user, or None."""
        return self._user_active.get(user_uuid)

    def remove(self, session_id: str) -> None:
        """Move session to disconnected pool for grace period."""
        session = self._sessions.pop(session_id, None)
        if session:
            # Clear reverse index
            if session.user_uuid and self._user_active.get(session.user_uuid) == session_id:
                del self._user_active[session.user_uuid]
            self._disconnected[session_id] = DisconnectedSession(
                handler=session.handler, disconnected_at=time.time()
            )
            logger.info(
                f"[{session_id}] Disconnected (active: {self.active_count}, "
                f"grace pool: {len(self._disconnected)})"
            )

    def active_sessions(
        self,
    ) -> list[tuple[str, SessionHandler, Callable[[], Awaitable[None]] | None]]:
        """Return (session_id, handler, close_callback) for all active sessions."""
        return [(sid, s.handler, s.close_callback) for sid, s in self._sessions.items()]

    def _evict_expired(self) -> None:
        """Remove disconnected sessions past the grace period."""
        now = time.time()
        grace = self._config.reconnect_grace_period_s
        expired = [
            sid for sid, ds in self._disconnected.items() if now - ds.disconnected_at > grace
        ]
        for sid in expired:
            self._disconnected.pop(sid)
            logger.info(f"[{sid}] Grace period expired, evicted")

    @property
    def active_count(self) -> int:
        return len(self._sessions)

    @property
    def grace_pool_count(self) -> int:
        return len(self._disconnected)
