"""Holds what POST /sessions stores until the WebSocket connects."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Awaitable, Callable

SaveMessageFn = Callable[..., Awaitable[None]]


@dataclass
class SessionMeta:
    """Metadata for a session, stored at POST /sessions."""

    session_db_id: int | None = None
    save_message: SaveMessageFn | None = None


class SessionManager:
    """Maps a session id to its metadata between POST /sessions and the WebSocket."""

    def __init__(self) -> None:
        self._meta: dict[str, SessionMeta] = {}

    def register(
        self,
        session_id: str,
        session_db_id: int | None = None,
        save_message: SaveMessageFn | None = None,
    ) -> None:
        """Store session metadata. Called at POST /sessions."""
        self._meta[session_id] = SessionMeta(
            session_db_id=session_db_id,
            save_message=save_message,
        )

    def pop_meta(self, session_id: str) -> SessionMeta:
        """Take the metadata stored at POST /sessions (empty if unknown)."""
        return self._meta.pop(session_id, SessionMeta())
