"""Echo cancellation using TTS reference buffer and RMS correlation.

Stores recent TTS output audio in a ring buffer. When new microphone audio
arrives, compares RMS energy ratios to detect echoes vs legitimate user speech.
"""

from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass

import numpy as np
import torch


@dataclass(frozen=True)
class EchoCancellerConfig:
    """Echo cancellation settings."""

    buffer_ms: int = 1000
    similarity_threshold: float = 0.6
    enabled: bool = True


class EchoCanceller:
    """Spectral echo detection using TTS reference buffer.

    Maintains a ring buffer of recent TTS output. When mic audio arrives,
    compares RMS energy ratios to determine if it's an echo or new speech.
    """

    def __init__(self, config: EchoCancellerConfig, sample_rate: int = 24000) -> None:
        self._config = config
        self._sample_rate = sample_rate
        # Buffer stores (audio_numpy, timestamp) tuples
        self._buffer: deque[tuple[np.ndarray, float]] = deque(
            maxlen=config.buffer_ms
        )

    def store_tts_audio(self, chunk: bytes) -> None:
        """Store TTS output for echo reference.

        Args:
            chunk: Float32 PCM audio bytes from TTS.
        """
        audio = np.frombuffer(chunk, dtype=np.float32).copy()
        self._buffer.append((audio, time.time()))

    def is_echo(self, mic_audio: torch.Tensor) -> bool:
        """Check if mic audio correlates with recent TTS output.

        Args:
            mic_audio: Float32 tensor at 24kHz from microphone.

        Returns:
            True if likely echo, False if legitimate speech.
        """
        if not self._config.enabled or not self._buffer:
            return False

        mic_np = mic_audio.cpu().numpy().astype(np.float32)
        mic_rms = float(np.sqrt(np.mean(mic_np ** 2)))

        # Silence is not echo
        if mic_rms < 0.001:
            return False

        now = time.time()
        buffer_window_s = self._config.buffer_ms / 1000.0

        # Check recent TTS chunks for correlation
        for tts_audio, tts_time in reversed(self._buffer):
            # Skip chunks older than buffer window
            if now - tts_time > buffer_window_s:
                break

            tts_rms = float(np.sqrt(np.mean(tts_audio ** 2)))
            if tts_rms < 0.001:
                continue

            # Normalized energy ratio
            ratio = min(mic_rms, tts_rms) / max(mic_rms, tts_rms)
            if ratio > self._config.similarity_threshold:
                return True

        return False

    def clear(self) -> None:
        """Clear reference buffer."""
        self._buffer.clear()

    @property
    def buffer_size(self) -> int:
        """Current number of chunks in reference buffer."""
        return len(self._buffer)
