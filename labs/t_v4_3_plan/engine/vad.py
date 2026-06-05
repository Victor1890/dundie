"""Voice Activity Detection using Silero VAD."""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from enum import Enum, auto

from config import VADConfig

try:
    import torch
except ImportError:
    torch = None  # type: ignore[assignment]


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
    audio_chunk: torch.Tensor | None = None  # Raw audio chunk
    is_complete: bool = False  # True when speech ended and phrase ready


class VADEngine:
    """Silero VAD with state tracking.

    Processes 24kHz audio chunks and detects speech start/end events.
    Resamples internally to 16kHz for Silero (512 samples = 32ms).
    Thread-safe via RLock.
    """

    def __init__(self, config: VADConfig) -> None:
        if torch is None:
            raise ImportError("torch is required for VADEngine")

        self._config = config
        self._model: torch.jit.ScriptModule | None = None
        self._lock = threading.RLock()
        self._initialized = False

        # State tracking (protected by _lock)
        self._is_speech: bool = False
        self._speech_start: float = 0.0
        self._silence_start: float = 0.0
        self._last_speech_end: float = 0.0

        # Audio accumulation (like old vad_processor.py)
        self._buffer: list[torch.Tensor] = []  # Accumulates during speech
        self._pre_roll: list[torch.Tensor] = []  # Pre-speech buffer (optional)

    def initialize(self) -> None:
        """Load Silero VAD model."""
        if self._initialized:
            return

        self._model, _ = torch.hub.load(
            repo_or_dir="snakers4/silero-vad",
            model="silero_vad",
            force_reload=False,
            onnx=False,
        )
        self._model.eval()
        self._silence_start = time.time()
        self._initialized = True

    def process(self, audio_chunk: torch.Tensor) -> VADResult:
        """Process a 24kHz audio chunk.

        Args:
            audio_chunk: Float32 tensor at 24kHz.

        Returns:
            VADResult with speech detection info and accumulated audio.
        """
        if not self._initialized:
            self.initialize()

        # Ensure correct format
        if audio_chunk.dtype != torch.float32:
            audio_chunk = audio_chunk.float()
        if audio_chunk.dim() > 1:
            audio_chunk = audio_chunk.squeeze()

        # Resample 24kHz → 16kHz for Silero
        if self._config.sample_rate == 24000 and len(audio_chunk) > 0:
            audio_chunk = self._resample(audio_chunk, 24000, 16000)

        # Silero requires exactly 512 samples at 16kHz (32ms)
        if len(audio_chunk) < 512:
            audio_chunk = torch.nn.functional.pad(
                audio_chunk, (0, 512 - len(audio_chunk)))

        vad_input = audio_chunk[:512]

        # Run VAD
        with torch.no_grad():
            speech_prob = self._model(vad_input, 16000).item()

        is_speech = speech_prob > self._config.threshold
        current_time = time.time()

        audio_for_result: torch.Tensor | None = None
        is_complete = False

        with self._lock:
            state = self._transition(is_speech, current_time, speech_prob)

            # Accumulate audio during speech
            if state == SpeechState.JUST_STARTED:
                self._buffer = [audio_chunk]  # Start fresh
            elif state == SpeechState.SPEAKING:
                self._buffer.append(audio_chunk)
            elif state == SpeechState.JUST_ENDED:
                # Speech ended - return complete phrase
                is_complete = True
                if self._buffer:
                    audio_for_result = torch.cat(self._buffer)
                self._buffer = []
            elif state == SpeechState.SILENCE:
                self._buffer = []

            speech_duration = 0.0
            silence_duration = 0.0

            if self._is_speech and self._speech_start > 0:
                speech_duration = (current_time - self._speech_start) * 1000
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
            self._speech_start = 0.0
            self._silence_start = time.time()
            self._last_speech_end = 0.0
            self._buffer = []
            self._pre_roll = []

        if self._model is not None:
            self._model.reset_states()

    def _transition(self, is_speech: bool, now: float, confidence: float) -> SpeechState:
        """Determine state transition (called under lock)."""
        min_speech_s = self._config.min_speech_ms / 1000
        min_silence_s = self._config.min_silence_ms / 1000

        if is_speech and not self._is_speech:
            # Speech started
            speech_duration = now - self._speech_start if self._speech_start > 0 else 0.0
            if speech_duration >= min_speech_s or self._speech_start == 0:
                self._is_speech = True
                self._speech_start = now
                self._silence_start = 0.0
                return SpeechState.JUST_STARTED

        elif is_speech and self._is_speech:
            # Still speaking
            self._silence_start = 0.0
            return SpeechState.SPEAKING

        elif not is_speech and self._is_speech:
            # Might be ending
            if self._silence_start == 0.0:
                self._silence_start = now

            silence_duration = now - self._silence_start
            if silence_duration >= min_silence_s:
                self._is_speech = False
                self._last_speech_end = now
                self._silence_start = now
                return SpeechState.JUST_ENDED

            return SpeechState.SPEAKING

        # Silence
        if self._silence_start == 0.0:
            self._silence_start = now
        return SpeechState.SILENCE

    @staticmethod
    def _resample(audio: torch.Tensor, orig_sr: int, target_sr: int) -> torch.Tensor:
        """Resample audio using linear interpolation."""
        if orig_sr == target_sr:
            return audio

        ratio = target_sr / orig_sr
        new_length = int(len(audio) * ratio)
        indices = torch.linspace(0, len(audio) - 1, new_length)
        return torch.interp(indices, torch.arange(len(audio).float(), device=audio.device), audio)

    @property
    def is_initialized(self) -> bool:
        """Check if model is loaded."""
        return self._initialized

    @property
    def last_speech_end(self) -> float:
        """Timestamp of last speech end (for echo cooldown)."""
        with self._lock:
            return self._last_speech_end
