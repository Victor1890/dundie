"""Session handler for WebSocket connections."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Awaitable, Callable

import torch

if TYPE_CHECKING:
    from config import AppConfig
    from pipeline import AudioCallback, ResponseCallback, SessionState

logger = logging.getLogger(__name__)

SaveMessageFn = Callable[..., Awaitable[None]]


class SessionHandler:
    """Per-connection transport layer.

    Owns the Pipeline instance and delegates all audio processing to it.
    Callbacks are set by main.py after construction.
    """

    def __init__(
        self,
        config: AppConfig,
        user_uuid: str | None = None,
        session_db_id: int | None = None,
        save_message: SaveMessageFn | None = None,
    ) -> None:
        self._config = config
        self._user_uuid = user_uuid
        self._session_db_id = session_db_id
        self._save_message = save_message
        self._pipeline = None  # type: ignore[assignment]
        self._handle_tts: ResponseCallback | None = None
        self._handle_audio: AudioCallback | None = None

    def set_handle_tts(self, handler: ResponseCallback) -> None:
        self._handle_tts = handler
        self._try_build_pipeline()

    def set_handle_audio(self, handler: AudioCallback) -> None:
        self._handle_audio = handler
        self._try_build_pipeline()

    def _try_build_pipeline(self) -> None:
        """Build pipeline once both callbacks are registered."""
        if self._pipeline is not None:
            return
        if self._handle_tts is None or self._handle_audio is None:
            return
        from pipeline import build_pipeline

        on_turn_end = None
        if self._session_db_id is not None and self._save_message is not None:
            session_db_id = self._session_db_id
            save_message = self._save_message

            async def _on_turn_end(user_text: str, assistant_text: str, latency_ms: float) -> None:
                await save_message(session_db_id, "user", user_text)
                await save_message(
                    session_db_id,
                    "assistant",
                    assistant_text,
                    latency_ms=latency_ms,
                )

            on_turn_end = _on_turn_end

        self._pipeline = build_pipeline(
            self._config, self._handle_tts, self._handle_audio, on_turn_end=on_turn_end
        )

    async def handle_audio(self, audio: torch.Tensor) -> None:
        """Process incoming audio chunk. Delegates to Pipeline."""
        if self._pipeline is None:
            logger.error(
                "handle_audio called but pipeline not built — callbacks not both registered"
            )
            return
        await self._pipeline.process_audio(audio)

    async def interrupt(self) -> None:
        """Interrupt current response. Delegates to Pipeline."""
        if self._pipeline is None:
            logger.error("interrupt called but pipeline not built")
            return
        await self._pipeline.interrupt()

    async def shutdown(self) -> None:
        """Release engine resources. Delegates to Pipeline."""
        if self._pipeline is not None:
            await self._pipeline.shutdown()
            self._pipeline = None

    @property
    def state(self) -> SessionState:
        """Current session state."""
        if self._pipeline is None:
            from pipeline import SessionState

            return SessionState.IDLE
        return self._pipeline.state

    @property
    def session_db_id(self) -> int | None:
        """DB session ID — set at creation, used by WS finally to close DB row."""
        return self._session_db_id
