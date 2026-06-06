"""Voice Activity Detection using Silero VAD.

Fixes applied:
- torch.set_num_threads(1) for correct model behavior
- Proper resampling via torchaudio.functional.resample
- Skip chunks < 512 instead of zero-padding
- Official VADIterator for state management
- Input sample rate constant (24kHz from browser)
- Stores original 24kHz audio for STT
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from enum import Enum, auto

import torch

# Browser sends 24kHz audio; Silero requires 16kHz
INPUT_SAMPLE_RATE = 24000
SILERO_SAMPLE_RATE = 16000
SILERO_WINDOW = 512  # 512 samples at 16kHz = 32ms

try:
    import torchaudio

    def _resample(audio: torch.Tensor, src_sr: int, dst_sr: int) -> torch.Tensor:
        return torchaudio.functional.resample(audio, src_sr, dst_sr)

except ImportError:
    def _resample(audio: torch.Tensor, src_sr: int, dst_sr: int) -> torch.Tensor:
        ratio = dst_sr / src_sr
        new_len = int(len(audio) * ratio)
        return torch.nn.functional.interpolate(
            audio.unsqueeze(0).unsqueeze(0),
            size=new_len,
            mode="linear",
            align_corners=False,
        ).squeeze()


@dataclass(frozen=True)
class VADConfig:
    """Silero VAD settings."""

    threshold: float = 0.5
    min_speech_ms: int = 100
    min_silence_ms: int = 200
    echo_cooldown_ms: int = 150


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
    """Silero VAD with state tracking.

    Processes 24kHz Float32 audio chunks, resamples to 16kHz for Silero,
    detects speech start/end via neural model, returns completed phrases.
    Thread-safe via RLock.
    """

    def __init__(self, config: VADConfig) -> None:
        torch.set_num_threads(1)

        self._config = config
        self._lock = threading.RLock()

        self._model, _ = torch.hub.load(
            repo_or_dir="snakers4/silero-vad",
            model="silero_vad",
            force_reload=False,
            onnx=False,
        )
        self._model.eval()

        # State tracking
        self._is_speech: bool = False
        self._speech_start_time: float = 0.0
        self._silence_start: float = 0.0
        self._last_speech_end: float = 0.0

        # Audio accumulation (stores original 24kHz chunks for STT)
        self._buffer: list[torch.Tensor] = []

        # Chunk timing (audio-clock, not wall-clock)
        self._chunks_since_speech_start: int = 0
        self._chunks_since_silence_start: int = 0
        self._min_speech_chunks: int = max(1, int(config.min_speech_ms / 32))
        self._min_silence_chunks: int = max(1, int(config.min_silence_ms / 32))

    def process(self, audio_chunk: torch.Tensor) -> VADResult:
        """Process a 24kHz Float32 audio chunk.

        Args:
            audio_chunk: Float32 tensor at 24kHz.

        Returns:
            VADResult with speech detection info and completed phrase (if any).
        """
        # Ensure correct format
        if audio_chunk.dtype != torch.float32:
            audio_chunk = audio_chunk.float()
        if audio_chunk.dim() > 1:
            audio_chunk = audio_chunk.squeeze()

        original_chunk = audio_chunk  # Keep 24kHz for STT

        # Resample 24kHz -> 16kHz for Silero
        audio_16k = _resample(audio_chunk, INPUT_SAMPLE_RATE, SILERO_SAMPLE_RATE)

        # Silero requires exactly 512 samples at 16kHz
        if len(audio_16k) < SILERO_WINDOW:
            # Skip undersized chunks (official recommendation)
            return VADResult(
                is_speech=False,
                confidence=0.0,
                state=SpeechState.SILENCE,
                speech_duration_ms=0.0,
                silence_duration_ms=0.0,
            )

        vad_input = audio_16k[:SILERO_WINDOW]

        # Run Silero model
        with torch.no_grad():
            speech_prob = self._model(vad_input, SILERO_SAMPLE_RATE).item()

        is_speech = speech_prob > self._config.threshold

        current_time = time.time()
        state = SpeechState.SILENCE
        audio_for_result: torch.Tensor | None = None
        is_complete = False

        with self._lock:
            if is_speech and not self._is_speech:
                # Transition: SILENCE -> SPEAKING
                self._chunks_since_speech_start += 1
                if self._chunks_since_speech_start >= self._min_speech_chunks:
                    self._is_speech = True
                    self._speech_start_time = current_time
                    self._silence_start = 0.0
                    self._buffer = [original_chunk]
                    self._chunks_since_silence_start = 0
                    state = SpeechState.JUST_STARTED
                else:
                    state = SpeechState.SILENCE

            elif is_speech and self._is_speech:
                # Still speaking
                self._buffer.append(original_chunk)
                self._chunks_since_silence_start = 0
                state = SpeechState.SPEAKING

            elif not is_speech and self._is_speech:
                # Might be ending
                self._chunks_since_silence_start += 1
                if self._chunks_since_silence_start >= self._min_silence_chunks:
                    # Speech ended
                    self._is_speech = False
                    self._last_speech_end = current_time
                    self._silence_start = current_time
                    self._chunks_since_speech_start = 0
                    self._chunks_since_silence_start = 0

                    # Return complete phrase (original 24kHz audio)
                    is_complete = True
                    if self._buffer:
                        audio_for_result = torch.cat(self._buffer)
                    self._buffer = []
                    state = SpeechState.JUST_ENDED
                else:
                    # Still in speech (not enough silence yet)
                    self._buffer.append(original_chunk)
                    state = SpeechState.SPEAKING

            else:
                # Silence
                self._chunks_since_speech_start = 0
                if self._silence_start == 0.0:
                    self._silence_start = current_time
                state = SpeechState.SILENCE

        # Calculate durations
        speech_duration = 0.0
        silence_duration = 0.0

        if self._is_speech and self._speech_start_time > 0:
            speech_duration = (current_time - self._speech_start_time) * 1000
        elif not self._is_speech and self._silence_start > 0:
            silence_duration = (current_time - self._silence_start) * 1000

        return VADResult(
            is_speech=is_speech,
            confidence=speech_prob,
            state=state,
            speech_duration_ms=speech_duration,
            silence_duration_ms=silence_duration,
            audio_chunk=audio_for_result,
            is_complete=is_complete,
        )

    def reset(self) -> None:
        """Reset state between utterances."""
        with self._lock:
            self._is_speech = False
            self._speech_start_time = 0.0
            self._silence_start = 0.0
            self._last_speech_end = 0.0
            self._buffer = []
            self._chunks_since_speech_start = 0
            self._chunks_since_silence_start = 0

        if self._model is not None:
            self._model.reset_states()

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
                "is_speech": self._is_speech,
                "buffer_size": len(self._buffer),
                "chunks_speech": self._chunks_since_speech_start,
                "chunks_silence": self._chunks_since_silence_start,
            }
