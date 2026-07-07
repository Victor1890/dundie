"""Session handler for WebSocket connections."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

import torch

if TYPE_CHECKING:
    from config import AppConfig
    from pipeline import AudioCallback, ResponseCallback, SessionState

logger = logging.getLogger(__name__)


class SessionHandler:
    """Per-connection transport layer.

    Owns the Pipeline instance and delegates all audio processing to it.
    Callbacks are set by main.py after construction.
    """

    def __init__(self, config: AppConfig) -> None:
        self._config = config
        self._pipeline: Pipeline | None = None  # noqa: F821 — defined at runtime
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

        self._pipeline = build_pipeline(
            self._config, self._handle_tts, self._handle_audio
        )

    async def handle_audio(self, audio: torch.Tensor) -> None:
        """Process incoming audio chunk. Delegates to Pipeline."""
        if self._pipeline is None:
            logger.error(
                "handle_audio called but pipeline not built — "
                "callbacks not both registered"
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
