"""Shared engine interfaces and data types.

Defines the canonical ``SpeechState`` / ``VADResult`` used by all VAD
backends, plus ``Protocol`` classes for VAD, STT, LLM and TTS engines so
that new backends can be added as drop-in replacements.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass
from enum import Enum, auto
from typing import Protocol, runtime_checkable

import torch

# ── VAD data types (canonical definitions) ────────────────────────────


class SpeechState(Enum):
    """Current speech state."""

    SILENCE = auto()
    SPEAKING = auto()
    JUST_STARTED = auto()
    JUST_ENDED = auto()


@dataclass(frozen=True)
class VADResult:
    """Result of VAD processing."""

    is_speech: bool
    confidence: float
    state: SpeechState
    speech_duration_ms: float
    silence_duration_ms: float
    audio_chunk: torch.Tensor | None = None


# ── STT data types ────────────────────────────────────────────────────


@dataclass(frozen=True)
class TranscriptionResult:
    """Result of STT processing."""

    text: str
    confidence: float
    duration_ms: float


# ── Engine protocols ──────────────────────────────────────────────────


@runtime_checkable
class VADEngine(Protocol):
    """Interface every VAD backend must satisfy."""

    def process(self, audio_chunk: torch.Tensor) -> VADResult: ...
    def get_accumulated_audio(self) -> torch.Tensor | None: ...
    def reset(self) -> None: ...


@runtime_checkable
class STTEngine(Protocol):
    """Interface every STT backend must satisfy."""

    def transcribe(self, audio: torch.Tensor) -> TranscriptionResult: ...
    def transcribe_partial(self, audio: torch.Tensor) -> TranscriptionResult: ...


@runtime_checkable
class LLMEngine(Protocol):
    """Interface every LLM backend must satisfy."""

    async def generate_stream(
        self, messages: list, system_prompt: str | None = None
    ) -> AsyncIterator[str]: ...
    async def close(self) -> None: ...


@runtime_checkable
class TTSEngine(Protocol):
    """Interface every TTS backend must satisfy."""

    async def synthesize_stream(
        self, text: str, chunk_size: int | None = None
    ) -> AsyncIterator[bytes]: ...
    async def close(self) -> None: ...
