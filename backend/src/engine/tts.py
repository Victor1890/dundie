"""Text-to-Speech using faster-qwen3-tts.

Outputs 24kHz float32 PCM audio.
Uses CUDA graph capture for true streaming (TTFA ~150-700ms depending on GPU).
"""

from __future__ import annotations

import asyncio
import logging
import queue
import time
from collections.abc import AsyncIterator
from dataclasses import dataclass

import numpy as np
import torch
from faster_qwen3_tts import FasterQwen3TTS, get_optimal_device

from src.config import TTSConfig

logger = logging.getLogger(__name__)

TARGET_SAMPLE_RATE = 24000


@dataclass(frozen=True)
class TTSResult:
    """Result of TTS processing."""

    audio: np.ndarray
    sample_rate: int
    duration_ms: float
    latency_ms: float


class TextToSpeech:
    """TTS using faster-qwen3-tts with CUDA graph acceleration.

    Generates speech using a preset speaker voice.
    Outputs 24kHz float32 mono audio.
    """

    def __init__(self, config: TTSConfig):
        self._config = config
        self._speaker: str = config.speaker
        self._language: str = config.language
        self._chunk_size: int = config.chunk_size
        self._model: FasterQwen3TTS | None = None
        self._backend: str = "none"
        self._load_model()

    def _load_model(self) -> None:
        """Load faster-qwen3-tts model."""
        model_id = self._config.model_id

        logger.info("Loading FasterQwen3TTS (%s, %s)", model_id, get_optimal_device())
        start = time.time()

        self._model = FasterQwen3TTS.from_pretrained(
            model_id,
            device=get_optimal_device(),
            dtype=torch.bfloat16 if get_optimal_device() == "cpu" else torch.float32,
            attn_implementation="sdpa",
        )

        logger.info("FasterQwen3TTS ready in %.1fs", time.time() - start)

    def _to_float32(self, audio: torch.Tensor | np.ndarray) -> np.ndarray:
        """Convert model output to float32 numpy array."""
        if isinstance(audio, torch.Tensor):
            return audio.detach().cpu().float().numpy()
        return np.asarray(audio, dtype=np.float32)

    # ------------------------------------------------------------------
    # Batch synthesis
    # ------------------------------------------------------------------

    def synthesize(self, text: str) -> TTSResult:
        """Synthesize speech from text (batch).

        Args:
            text: Text to convert to speech.

        Returns:
            TTSResult with audio waveform and metadata.
        """
        if self._model is None:
            raise RuntimeError("Model not loaded")

        start_time = time.perf_counter()

        audio_list, sr = self._model.generate_custom_voice(
            text=text,
            speaker=self._speaker,
            language=self._language,
        )
        audio_np = self._to_float32(audio_list[0])

        duration_ms = (len(audio_np) / TARGET_SAMPLE_RATE) * 1000
        latency_ms = (time.perf_counter() - start_time) * 1000

        return TTSResult(
            audio=audio_np,
            sample_rate=TARGET_SAMPLE_RATE,
            duration_ms=duration_ms,
            latency_ms=latency_ms,
        )

    # ------------------------------------------------------------------
    # Streaming synthesis
    # ------------------------------------------------------------------

    async def synthesize_stream(
        self,
        text: str,
        chunk_size: int | None = None,
    ) -> AsyncIterator[bytes]:
        """Synthesize speech and stream audio chunks via CUDA graphs.

        Args:
            text: Text to convert to speech.
            chunk_size: Codec steps per chunk (default from config).

        Yields:
            Binary audio chunks (float32 PCM).
        """
        if self._model is None:
            raise RuntimeError("Model not loaded")

        async for chunk in self._stream_faster(text, chunk_size or self._chunk_size):
            yield chunk

    async def _stream_faster(self, text: str, chunk_size: int) -> AsyncIterator[bytes]:
        """True streaming via faster-qwen3-tts CUDA graphs.

        Runs the sync generator in a thread and bridges to async via queue.
        """
        q: queue.Queue[bytes | None] = queue.Queue()

        def _produce():
            try:
                for audio_chunk, _sr, _timing in self._model.generate_custom_voice_streaming(
                    text=text,
                    speaker=self._speaker,
                    language=self._language,
                    chunk_size=chunk_size,
                ):
                    audio_np = self._to_float32(audio_chunk)
                    q.put_nowait(audio_np.tobytes())
            finally:
                q.put_nowait(None)

        loop = asyncio.get_running_loop()
        loop.run_in_executor(None, _produce)

        while True:
            chunk = await loop.run_in_executor(None, q.get)
            if chunk is None:
                break
            yield chunk

    # ------------------------------------------------------------------
    # Cleanup
    # ------------------------------------------------------------------

    async def close(self):
        """Release model resources."""
        self._model = None
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
