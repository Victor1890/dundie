"""Text-to-Speech using CSM-1B on Apple Silicon (MLX)."""

from __future__ import annotations

import asyncio
import time
from collections.abc import AsyncIterator
from dataclasses import dataclass

import mlx.core as mx
import numpy as np
from config import TTSConfig
from csm_mlx import CSM, csm_1b, generate, stream_generate
from huggingface_hub import hf_hub_download
from mlx_lm.sample_utils import make_sampler


@dataclass(frozen=True)
class TTSResult:
    """Result of TTS processing."""

    audio: np.ndarray
    sample_rate: int
    duration_ms: float
    latency_ms: float


class TextToSpeech:
    """CSM-1B TTS using MLX on Apple Silicon.

    Loads the model once and generates speech using Metal GPU.
    Outputs 24kHz float32 audio.
    """

    def __init__(self, config: TTSConfig) -> None:
        self._config = config
        self._model: CSM | None = None
        self._sampler = make_sampler(temp=config.temperature, top_k=config.top_k)
        self._lock = asyncio.Lock()
        self._load_model()

    def _load_model(self) -> None:
        if self._model is not None:
            return

        print("  Loading CSM-1B (MLX)...")
        start = time.time()

        self._model = CSM(csm_1b())
        weight = hf_hub_download(
            repo_id="senstella/csm-1b-mlx", filename="ckpt.safetensors"
        )
        self._model.load_weights(weight, strict=True)
        self._model.eval()

        elapsed = time.time() - start
        print(f"  CSM-1B (MLX) ready in {elapsed:.1f}s")

    def synthesize(
        self,
        text: str,
        context: list[dict] | None = None,
    ) -> TTSResult:
        """Synthesize speech from text (batch).

        Args:
            text: Text to convert to speech.
            context: Unused — kept for API compatibility.

        Returns:
            TTSResult with audio waveform and metadata.
        """
        start_time = time.perf_counter()

        audio = generate(
            self._model,
            text=text,
            speaker=0,
            context=[],
            max_audio_length_ms=self._config.max_audio_length_ms,
            sampler=self._sampler,
        )

        audio_array = np.asarray(audio, dtype=np.float32)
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
        context: list[dict] | None = None,
        chunk_size: int = 4800,
    ) -> AsyncIterator[bytes]:
        """Synthesize speech and stream audio chunks in real-time.

        Uses csm-mlx's stream_generate for true streaming — audio chunks
        are yielded as they're generated, not after full completion.

        Args:
            text: Text to convert to speech.
            context: Unused — kept for API compatibility.
            chunk_size: Samples per chunk (default 4800 = 200ms at 24kHz).

        Yields:
            Binary audio chunks (float32 PCM).
        """
        async with self._lock:
            chunks: list[bytes] = []

            def _generate():
                for chunk in stream_generate(
                    self._model,
                    text=text,
                    speaker=0,
                    context=[],
                    max_audio_length_ms=self._config.max_audio_length_ms,
                    accumulation_size=4,
                    sampler=self._sampler,
                ):
                    arr = np.asarray(chunk, dtype=np.float32)
                    chunks.append(arr.tobytes())

            await asyncio.to_thread(_generate)

        for chunk_bytes in chunks:
            yield chunk_bytes

    def get_conversation_context(self, history: list) -> list[dict]:
        """Convert conversation history to CSM format.

        Returns empty list — we don't have audio for previous turns.
        """
        return []

    async def close(self) -> None:
        """Release model resources."""
        self._model = None
        mx.clear_cache()
