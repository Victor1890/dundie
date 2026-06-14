"""Text-to-Speech using CSM-1B via PyTorch (Linux/Windows/CUDA)."""

from __future__ import annotations

import asyncio
import time
from collections.abc import AsyncIterator
from dataclasses import dataclass

import numpy as np
import torch
from config import TTSConfig, get_device


@dataclass(frozen=True)
class TTSResult:
    """Result of TTS processing."""

    audio: np.ndarray
    sample_rate: int
    duration_ms: float
    latency_ms: float


class TextToSpeechPyTorch:
    """CSM-1B TTS using Sesame's official PyTorch Generator.

    Loads the model once and generates speech using CUDA/CPU.
    Outputs 24kHz float32 audio.
    """

    def __init__(self, config: TTSConfig) -> None:
        self._config = config
        self._device = get_device()
        self._generator = None
        self._lock = asyncio.Lock()
        self._load_model()

    def _load_model(self) -> None:
        if self._generator is not None:
            return

        from engine._pytorch_vendor.generator import load_csm_1b

        print(f"  Loading CSM-1B (PyTorch, device={self._device})...")
        start = time.time()

        self._generator = load_csm_1b(device=self._device)

        elapsed = time.time() - start
        print(f"  CSM-1B (PyTorch) ready in {elapsed:.1f}s")

    def synthesize(
        self,
        text: str,
    ) -> TTSResult:
        """Synthesize speech from text (batch).

        Args:
            text: Text to convert to speech.
            context: Unused — kept for API compatibility.

        Returns:
            TTSResult with audio waveform and metadata.
        """
        start_time = time.perf_counter()

        audio = self._generator.generate(
            text=text,
            speaker=0,
            context=[],
            max_audio_length_ms=self._config.max_audio_length_ms,
            temperature=self._config.temperature,
            topk=self._config.top_k,
        )

        audio_array = audio.cpu().float().numpy()
        duration_ms = (len(audio_array) / self._config.sample_rate) * 1000
        latency_ms = (time.perf_counter() - start_time) * 1000

        return TTSResult(
            audio=audio_array,
            sample_rate=self._config.sample_rate,
            duration_ms=duration_ms,
            latency_ms=latency_ms,
        )

    async def synthesize_stream(
        self,
        text: str,
        chunk_size: int = 4800,
    ) -> AsyncIterator[bytes]:
        """Synthesize speech and stream audio chunks.

        PyTorch backend generates full audio then chunks it.
        For true streaming, use the MLX backend on Apple Silicon.

        Args:
            text: Text to convert to speech.
            context: Unused — kept for API compatibility.
            chunk_size: Samples per chunk (default 4800 = 200ms at 24kHz).

        Yields:
            Binary audio chunks (float32 PCM).
        """
        async with self._lock:
            result = await asyncio.to_thread(self.synthesize, text)

        audio = result.audio
        total_samples = len(audio)

        for i in range(0, total_samples, chunk_size):
            chunk = audio[i: i + chunk_size]
            yield chunk.astype(np.float32).tobytes()

    async def close(self) -> None:
        """Release model resources."""
        self._generator = None
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
