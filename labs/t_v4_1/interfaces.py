from __future__ import annotations
from abc import ABC, abstractmethod
from typing import Tuple, Optional
import numpy as np
from models import VADState


class IAudioProcessor(ABC):
    """Converts raw PCM bytes into numeric representations."""

    @abstractmethod
    def calculate_rms(self, audio_bytes: bytes) -> float:
        """Return RMS energy of raw int16 PCM bytes."""

    @abstractmethod
    def to_float32(self, audio_bytes: bytes) -> np.ndarray:
        """Convert raw int16 PCM bytes to normalised float32 array."""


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
        speech: bool,
    ) -> Tuple[VADState, Optional[bytes]]:
        """
        Feed one audio chunk into the VAD state machine.

        Returns updated state and a completed phrase (bytes) when a phrase
        boundary is detected, or None otherwise.
        """

    @abstractmethod
    def is_speech(self, audio_bytes: bytes, state: "VADState") -> bool:
        """Return True if audio_bytes contains speech frames."""


class ISessionHandler(ABC):
    """Manages the full lifecycle of a single WebSocket session."""

    @abstractmethod
    async def run(self) -> None:
        """Start all coroutines (inbound, model loop, outbound) and wait."""
