"""Text-to-Speech using CSM-1B — platform-aware factory.

Automatically selects the best backend:
  - Apple Silicon (macOS ARM64) → MLX backend (Metal GPU)
  - Linux/Windows/CUDA          → PyTorch backend
"""

from __future__ import annotations

import platform
import sys
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class TTSResult:
    """Result of TTS processing."""

    audio: np.ndarray
    sample_rate: int
    duration_ms: float
    latency_ms: float


def _is_apple_silicon() -> bool:
    return sys.platform == "darwin" and platform.machine() == "arm64"


if _is_apple_silicon():
    from engine._mlx_backend import TextToSpeechMLX as TextToSpeech
else:
    from engine._pytorch_backend import TextToSpeechPyTorch as TextToSpeech


__all__ = ["TextToSpeech", "TTSResult"]
