"""Voice Activity Detection using RMS energy."""

from __future__ import annotations

import threading
from collections import deque
from dataclasses import dataclass
from enum import Enum, auto

import torch
from config import RMSVADConfig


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
    is_complete: bool = False


class VADEngine:
    """RMS-based VAD with state tracking.

    Processes 24kHz Float32 audio chunks, computes RMS directly on
    float32 tensors, and detects speech start/end via energy threshold.
    Returns completed phrases as Float32 tensors.
    """

    def __init__(self, config: RMSVADConfig) -> None:
        self._config = config
        self._lock = threading.RLock()

        # Auto-scale threshold: if > 1.0, assume int16-range and convert to float32
        self._float_threshold = (
            config.threshold / 32768.0 if config.threshold > 1.0 else config.threshold
        )

        # State tracking
        self._state: str = "WAITING"
        self._phrase_id: int = 0
        self._silence_counter: int = 0
        self._current_phrase: list[torch.Tensor] = []
        self._pre_roll: deque[torch.Tensor] = deque(maxlen=self._pre_roll_chunks)
        self._speech_start: float = 0.0
        self._last_speech_end: float = 0.0

    @property
    def _pre_roll_chunks(self) -> int:
        return self._config.pre_roll_chunks

    def process(self, audio_chunk: torch.Tensor) -> VADResult:
        """Process a 24kHz Float32 audio chunk.

        Args:
            audio_chunk: Float32 tensor at 24kHz.

        Returns:
            VADResult with speech detection info and completed phrase (if any).
        """
        import time

        # Ensure correct format
        if audio_chunk.dtype != torch.float32:
            audio_chunk = audio_chunk.float()
        if audio_chunk.dim() > 1:
            audio_chunk = audio_chunk.squeeze()

        # Compute RMS directly on float32 tensor (no int16 conversion)
        rms = float(torch.sqrt(torch.mean(audio_chunk.pow(2))).item())
        is_speech = rms >= self._float_threshold

        # Track timing
        current_time = time.time()
        speech_duration = 0.0
        silence_duration = 0.0
        state = SpeechState.SILENCE
        completed_phrase: torch.Tensor | None = None

        with self._lock:
            self._pre_roll.append(audio_chunk)

            if self._state == "WAITING":
                if is_speech:
                    # Start recording
                    self._state = "RECORDING"
                    self._silence_counter = 0
                    self._current_phrase = []
                    self._speech_start = current_time

                    # Flush pre-roll into phrase
                    self._current_phrase.extend(self._pre_roll)
                    self._current_phrase.append(audio_chunk)

                    state = SpeechState.JUST_STARTED
                else:
                    state = SpeechState.SILENCE

            elif self._state == "RECORDING":
                self._current_phrase.append(audio_chunk)

                if not is_speech or len(
                    self._current_phrase
                ) >= self._config.max_phrase_chunks:
                    self._silence_counter += 1

                    if self._silence_counter >= self._config.min_silence_chunks:
                        # Complete phrase
                        completed_phrase = torch.cat(self._current_phrase)
                        self._phrase_id += 1
                        self._state = "WAITING"
                        self._silence_counter = 0
                        self._current_phrase = []
                        self._last_speech_end = current_time

                        state = SpeechState.JUST_ENDED
                    else:
                        state = SpeechState.SPEAKING
                else:
                    self._silence_counter = 0
                    state = SpeechState.SPEAKING

            # Calculate durations
            if self._state == "RECORDING" and self._speech_start > 0:
                speech_duration = (current_time - self._speech_start) * 1000
            elif self._state == "WAITING" and self._last_speech_end > 0:
                silence_duration = (current_time - self._last_speech_end) * 1000

        # Completed phrase is already a float32 tensor — no conversion needed
        is_complete = completed_phrase is not None

        return VADResult(
            is_speech=is_speech,
            confidence=rms,
            state=state,
            speech_duration_ms=speech_duration,
            silence_duration_ms=silence_duration,
            audio_chunk=completed_phrase,
            is_complete=is_complete,
        )

    def reset(self) -> None:
        """Reset state between utterances."""
        with self._lock:
            self._state = "WAITING"
            self._phrase_id = 0
            self._silence_counter = 0
            self._current_phrase = []
            self._pre_roll.clear()
            self._speech_start = 0.0
            self._last_speech_end = 0.0

    def get_accumulated_audio(self) -> torch.Tensor | None:
        """Get current in-progress speech audio for partial STT."""
        with self._lock:
            if self._current_phrase:
                return torch.cat(self._current_phrase)
            return None

    @property
    def last_speech_end(self) -> float:
        """Timestamp of last speech end (for echo cooldown)."""
        with self._lock:
            return self._last_speech_end

    @property
    def stats(self) -> dict:
        """Current VAD statistics."""
        with self._lock:
            return {
                "state": self._state,
                "phrase_id": self._phrase_id,
                "silence_counter": self._silence_counter,
                "phrase_size": len(self._current_phrase),
            }
