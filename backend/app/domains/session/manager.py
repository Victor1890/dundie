"""Manages per-connection Pipeline instances."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import TYPE_CHECKING, Awaitable, Callable

if TYPE_CHECKING:
    from config import AppConfig
    from pipeline import (
        AudioCallback,
        Pipeline,
        ResponseCallback,
        SaveMessageFn,
    )

logger = logging.getLogger(__name__)


class SessionConflictError(Exception):
    """Raised when a session_id is already actively connected."""


@dataclass
class SessionMeta:
    """Metadata for a session, stored before Pipeline is built."""

    session_db_id: int | None = None
    save_message: SaveMessageFn | None = None


@dataclass
class ManagedSession:
    """A pipeline paired with its close callback."""

    pipeline: Pipeline
    close_callback: Callable[[], Awaitable[None]] | None = None


@dataclass
class DisconnectedSession:
    """A pipeline in the grace-period pool after disconnect."""

    pipeline: Pipeline
    meta: SessionMeta
    disconnected_at: float = 0.0


class SessionManager:
    """Owns the per-session pipeline dict.

    Two-phase lifecycle:
    1. ``register()`` — called at POST /sessions, stores metadata only.
    2. ``connect()`` — called at WS connect, builds Pipeline via factory.

    On disconnect, pipelines move to a grace-period pool so a reconnecting
    client can resume within the window.
    """

    def __init__(self, config: AppConfig) -> None:
        self._config = config
        self._meta: dict[str, SessionMeta] = {}
        self._sessions: dict[str, ManagedSession] = {}
        self._disconnected: dict[str, DisconnectedSession] = {}

    def register(
        self,
        session_id: str,
        session_db_id: int | None = None,
        save_message: SaveMessageFn | None = None,
    ) -> None:
        """Store session metadata. Called at POST /sessions (no engines yet)."""
        self._meta[session_id] = SessionMeta(
            session_db_id=session_db_id,
            save_message=save_message,
        )

    def pop_meta(self, session_id: str) -> SessionMeta:
        """Take the metadata stored at POST /sessions (empty if unknown)."""
        return self._meta.pop(session_id, SessionMeta())

    def connect(
        self,
        session_id: str,
        on_message: ResponseCallback,
        on_audio: AudioCallback,
        close_callback: Callable[[], Awaitable[None]] | None = None,
    ) -> Pipeline:
        """Build Pipeline and register as active. Called at WS connect.

        Three cases:
        1. In disconnected pool + within grace → reattach with new callbacks.
        2. In active sessions → reject (SessionConflictError).
        3. Neither → fresh build via factory.

        Raises ``SessionConflictError`` if *session_id* is already active.
        """
        self._evict_expired()

        print(f"[{session_id}] SessionManager.connect() called (active: {self.active_count}, grace pool: {self.grace_pool_count})")

        print(f"[{session_id}] Active sessions: {session_id in self._disconnected} | {session_id in self._sessions}")
        # Case 1: reconnecting from disconnected pool
        if session_id in self._disconnected:
            disconnected = self._disconnected.pop(session_id)
            meta = disconnected.meta
            # Rebuild pipeline with new callbacks (old engines are gone)
            pipeline = self._build_pipeline(
                session_id, meta, on_message, on_audio
            )
            session = ManagedSession(
                pipeline=pipeline, close_callback=close_callback)
            self._sessions[session_id] = session
            print(f"[{session_id}] Reconnected (active: {self.active_count})")
            return pipeline

        # Case 2: already actively connected → reject
        if session_id in self._sessions:
            raise SessionConflictError(session_id)

        # Case 3: fresh build
        meta = self._meta.pop(session_id, SessionMeta())

        print(
            f"[{session_id}] Fresh connect (active: {self.active_count}) | meta: {meta}")
        pipeline = self._build_pipeline(
            session_id, meta, on_message, on_audio
        )

        self._sessions[session_id] = ManagedSession(
            pipeline=pipeline, close_callback=close_callback
        )
        print(f"[{session_id}] Pipeline created (active: {self.active_count})")
        return pipeline

    def _build_pipeline(
        self,
        session_id: str,
        meta: SessionMeta,
        on_message: ResponseCallback,
        on_audio: AudioCallback,
    ) -> Pipeline:
        """Build a Pipeline via the factory. Engines load here (lazy CUDA)."""
        from pipeline import build_pipeline

        return build_pipeline(
            config=self._config,
            on_message=on_message,
            on_audio=on_audio,
            session_db_id=meta.session_db_id,
            save_message=meta.save_message,
        )

    def get(self, session_id: str) -> Pipeline | None:
        session = self._sessions.get(session_id)
        return session.pipeline if session else None

    def remove(self, session_id: str) -> None:
        """Move session to disconnected pool for grace period."""
        session = self._sessions.pop(session_id, None)
        if session:
            meta = self._meta.get(session_id, SessionMeta())
            self._disconnected[session_id] = DisconnectedSession(
                pipeline=session.pipeline,
                meta=meta,
                disconnected_at=time.time(),
            )
            print(
                f"[{session_id}] Disconnected (active: {self.active_count}, "
                f"grace pool: {len(self._disconnected)})"
            )

    def active_sessions(
        self,
    ) -> list[tuple[str, Pipeline, Callable[[], Awaitable[None]] | None]]:
        """Return (session_id, pipeline, close_callback) for all active sessions."""
        return [(sid, s.pipeline, s.close_callback) for sid, s in self._sessions.items()]

    def _evict_expired(self) -> None:
        """Remove disconnected sessions past the grace period."""
        now = time.time()
        grace = self._config.reconnect_grace_period_s
        expired = [
            sid for sid, ds in self._disconnected.items() if now - ds.disconnected_at > grace
        ]
        for sid in expired:
            self._disconnected.pop(sid)
            self._meta.pop(sid, None)
            logger.info(f"[{sid}] Grace period expired, evicted")

    @property
    def active_count(self) -> int:
        return len(self._sessions)

    @property
    def grace_pool_count(self) -> int:
        return len(self._disconnected)
