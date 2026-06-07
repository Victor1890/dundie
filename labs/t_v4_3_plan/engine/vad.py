"""Voice Activity Detection using RMS energy."""

from __future__ import annotations

import threading
from collections import deque
from dataclasses import dataclass
from enum import Enum, auto

import numpy as np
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

    Processes 24kHz Float32 audio chunks, converts to Int16 bytes,
    and detects speech start/end via RMS energy threshold.
    Returns completed phrases as Float32 tensors.
    """

    def __init__(self, config: RMSVADConfig) -> None:
        self._config = config
        self._lock = threading.RLock()

        # State tracking
        self._state: str = "WAITING"
        self._phrase_id: int = 0
        self._silence_counter: int = 0
        self._current_phrase: bytearray = bytearray()
        self._pre_roll: deque[bytes] = deque(maxlen=self._pre_roll_chunks)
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

        # Convert Float32 tensor -> Int16 bytes for RMS calculation
        audio_np = audio_chunk.numpy()
        audio_int16 = (audio_np * 32768).clip(-32768, 32767).astype(np.int16)
        audio_bytes = audio_int16.tobytes()

        # Calculate RMS
        rms = self._calculate_rms(audio_bytes)
        is_speech = rms >= self._config.threshold

        # Track timing
        current_time = time.time()
        speech_duration = 0.0
        silence_duration = 0.0
        state = SpeechState.SILENCE
        completed_phrase: bytes | None = None

        with self._lock:
            self._pre_roll.append(audio_bytes)

            if self._state == "WAITING":
                if is_speech:
                    # Start recording
                    self._state = "RECORDING"
                    self._silence_counter = 0
                    self._current_phrase = bytearray()
                    self._speech_start = current_time

                    # Flush pre-roll into phrase
                    for chunk in self._pre_roll:
                        self._current_phrase.extend(chunk)
                    self._current_phrase.extend(audio_bytes)

                    state = SpeechState.JUST_STARTED
                else:
                    state = SpeechState.SILENCE

            elif self._state == "RECORDING":
                self._current_phrase.extend(audio_bytes)

                if not is_speech or len(
                    self._current_phrase
                ) >= self._config.max_phrase_chunks * len(audio_bytes):
                    self._silence_counter += 1

                    if self._silence_counter >= self._config.min_silence_chunks:
                        # Complete phrase
                        completed_phrase = bytes(self._current_phrase)
                        self._phrase_id += 1
                        self._state = "WAITING"
                        self._silence_counter = 0
                        self._current_phrase = bytearray()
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

        # Convert completed phrase bytes -> Float32 tensor for STT
        audio_tensor: torch.Tensor | None = None
        is_complete = False
        if completed_phrase is not None:
            is_complete = True
            samples = (
                np.frombuffer(completed_phrase, dtype=np.int16).astype(np.float32)
                / 32768.0
            )
            audio_tensor = torch.from_numpy(samples)

        return VADResult(
            is_speech=is_speech,
            confidence=rms,
            state=state,
            speech_duration_ms=speech_duration,
            silence_duration_ms=silence_duration,
            audio_chunk=audio_tensor,
            is_complete=is_complete,
        )

    def reset(self) -> None:
        """Reset state between utterances."""
        with self._lock:
            self._state = "WAITING"
            self._phrase_id = 0
            self._silence_counter = 0
            self._current_phrase = bytearray()
            self._pre_roll.clear()
            self._speech_start = 0.0
            self._last_speech_end = 0.0

    def _calculate_rms(self, audio_bytes: bytes) -> float:
        samples = np.frombuffer(audio_bytes, dtype=np.int16)
        if len(samples) == 0:
            return 0.0
        samples = samples.astype(np.float32)
        return float(np.sqrt(np.mean(samples**2)))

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
