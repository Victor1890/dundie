from __future__ import annotations
import asyncio
from abc import ABC, abstractmethod
from typing import Tuple, Optional, Dict, List
import numpy as np
import torch
from models import VADState


class ITranscriber(ABC):
    """Transcribes a PCM audio phrase to text."""

    @abstractmethod
    def transcribe(self, audio_bytes: bytes) -> str:
        """Return transcript string for the given audio phrase."""


class IVADProcessor(ABC):
    """Voice Activity Detection state machine."""

    @abstractmethod
    def create_state(self) -> VADState:
        """Return a fresh, initialised VAD state object."""

    @abstractmethod
    def process_chunk(
        self,
        data: bytes,
        state: VADState,
    ) -> Tuple[VADState, Optional[bytes]]:
        """
        Per-frame VAD state machine. Returns updated state and completed
        phrase bytes when phrase boundary detected, else None.
        """

    @abstractmethod
    def is_speech(self, audio_bytes: bytes) -> bool:
        """Stateless first-frame speech check. Fast path for interrupt detection."""


class IFrameAggregator(ABC):
    """Collects arbitrary incoming chunks into fixed-size audio frames."""

    @abstractmethod
    def add_bytes(self, data: bytes) -> List[bytes]:
        """Buffer data and return list of complete frames."""

    @abstractmethod
    def flush(self) -> Optional[bytes]:
        """Return any remaining partial frame data."""

    @abstractmethod
    def reset(self) -> None:
        """Clear internal buffer (e.g. on interrupt)."""


class IMimiCodec(ABC):
    """Neural audio codec for encoding/decoding discrete tokens."""

    @property
    @abstractmethod
    def sample_rate(self) -> int:
        """Native sample rate of the codec."""

    @abstractmethod
    def encode(self, audio: torch.Tensor) -> torch.Tensor:
        """
        Encode audio tensor to discrete codes.
        audio: (batch, channels, samples) -> codes: (batch, quantizers, frames)
        """

    @abstractmethod
    def decode(self, codes: torch.Tensor) -> torch.Tensor:
        """
        Decode discrete codes back to audio waveform.
        codes: (batch, quantizers, frames) -> audio: (batch, samples)
        """

    @abstractmethod
    def reset_state(self) -> None:
        """Reset internal codec state (call on interrupt)."""


class ISessionHandler(ABC):
    """Manages the full lifecycle of a single WebSocket session."""

    @abstractmethod
    async def run(self) -> None:
        """Start all coroutines (inbound, model loop, outbound) and wait."""


class ISessionManager(ABC):
    """Manages shared state between transcription and audio endpoints."""

    @abstractmethod
    def register(self, session_id: str) -> asyncio.Queue[bytes]:
        """Create and return an audio queue for a session."""

    @abstractmethod
    def get_audio_queue(self, session_id: str) -> Optional[asyncio.Queue[bytes]]:
        """Get the audio queue for a session."""

    @abstractmethod
    def unregister(self, session_id: str) -> None:
        """Remove session state on disconnect."""
