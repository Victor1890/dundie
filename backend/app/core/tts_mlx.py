"""Text-to-Speech using mlx-audio on Apple Silicon.

Outputs 24kHz float32 PCM audio via MLX/Metal backend.
"""

from __future__ import annotations

import asyncio
import logging
import queue
import time
from collections.abc import AsyncIterator
from dataclasses import dataclass

import numpy as np
from config import TTSConfig

logger = logging.getLogger(__name__)

TARGET_SAMPLE_RATE = 24000

# ponytail: MLX model ID — 8bit quantized for 8GB Macs
MLX_MODEL_ID = "mlx-community/Qwen3-TTS-12Hz-0.6B-CustomVoice-8bit"


@dataclass(frozen=True)
class TTSResult:
    """Result of TTS processing."""

    audio: np.ndarray
    sample_rate: int
    duration_ms: float
    latency_ms: float


class MLXTextToSpeech:
    """TTS using mlx-audio on Apple Silicon.

    Generates speech using a preset speaker voice.
    Outputs 24kHz float32 mono audio.
    """

    def __init__(self, config: TTSConfig):
        self._config = config
        self._speaker: str = config.speaker
        self._language: str = config.language
        self._chunk_size: int = config.chunk_size
        self._model = None
        self._load_model()

    def _load_model(self) -> None:
        """Load mlx-audio model."""
        from mlx_audio.tts.utils import load_model

        model_id = self._config.model_id or MLX_MODEL_ID
        logger.info("Loading MLX TTS (%s)", model_id)
        start = time.time()

        self._model = load_model(model_id)

        logger.info("MLX TTS ready in %.1fs", time.time() - start)

    def _to_float32(self, audio) -> np.ndarray:
        """Convert model output to float32 numpy array."""
        if hasattr(audio, "numpy"):
            return np.asarray(audio.numpy(), dtype=np.float32)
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

        results = list(self._model.generate_custom_voice(
            text=text,
            speaker=self._speaker,
            language=self._language,
        ))
        audio_np = self._to_float32(results[0].audio)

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
        """Synthesize speech and stream audio chunks.

        Args:
            text: Text to convert to speech.
            chunk_size: Ignored for MLX backend.

        Yields:
            Binary audio chunks (float32 PCM).
        """
        if self._model is None:
            raise RuntimeError("Model not loaded")

        async for chunk in self._stream_mlx(text):
            yield chunk

    async def _stream_mlx(self, text: str) -> AsyncIterator[bytes]:
        """Streaming via mlx-audio generate_custom_voice.

        Runs the sync generator in a thread and bridges to async via queue.
        """
        q: queue.Queue[bytes | None] = queue.Queue()

        def _produce():
            try:
                for result in self._model.generate_custom_voice(
                    text=text,
                    speaker=self._speaker,
                    language=self._language,
                ):
                    audio_np = self._to_float32(result.audio)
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
