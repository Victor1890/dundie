"""Text-to-Speech using mlx-audio on Apple Silicon.

Outputs 24kHz float32 PCM audio via MLX/Metal backend.

The implementation is designed to:
- Prevent concurrent TTS generations.
- Apply backpressure with a bounded queue.
- Avoid materializing all generation results with list().
- Release temporary NumPy/byte buffers promptly.
- Clear the MLX cache after each generated text chunk.
- Support cancellation between text chunks.
- Keep memory usage bounded for long text.
"""

from __future__ import annotations

import asyncio
import logging
import queue
import re
import threading
import time
from collections.abc import AsyncIterator
from dataclasses import dataclass

import mlx.core as mx
import numpy as np
from config import TTSConfig

logger = logging.getLogger(__name__)

TARGET_SAMPLE_RATE = 24000

# MLX model ID — 8bit quantized for lower-memory Apple Silicon Macs.
MLX_MODEL_ID = "mlx-community/Qwen3-TTS-12Hz-0.6B-CustomVoice-8bit"

# Keep generated text relatively small.
#
# Smaller chunks reduce the amount of intermediate memory required by
# the TTS model and also allow audio to start playing sooner.
MAX_CHUNK_CHARS = 150

# Maximum number of encoded audio chunks waiting for the consumer.
#
# This is intentionally small. The producer must not generate unlimited
# audio ahead of the WebSocket/audio consumer.
AUDIO_QUEUE_SIZE = 2


def _chunk_text(
    text: str,
    max_chars: int = MAX_CHUNK_CHARS,
) -> list[str]:
    """Split text into bounded sentence-aware chunks.

    The function prefers sentence boundaries but guarantees that a single
    extremely long sentence will not exceed max_chars.
    """

    text = re.sub(r"\s+", " ", text).strip()

    if not text:
        return []

    if len(text) <= max_chars:
        return [text]

    sentences = re.split(r"(?<=[.!?])\s+", text)

    chunks: list[str] = []
    current: list[str] = []
    current_length = 0

    for sentence in sentences:
        sentence = sentence.strip()

        if not sentence:
            continue

        # Handle a sentence that is itself larger than max_chars.
        if len(sentence) > max_chars:
            # Flush the current sentence group first.
            if current:
                chunks.append(" ".join(current))
                current = []
                current_length = 0

            # Hard split the oversized sentence.
            for start in range(0, len(sentence), max_chars):
                part = sentence[start:start + max_chars].strip()

                if part:
                    chunks.append(part)

            continue

        separator_length = 1 if current else 0
        new_length = current_length + separator_length + len(sentence)

        if current and new_length > max_chars:
            chunks.append(" ".join(current))

            current = [sentence]
            current_length = len(sentence)
        else:
            current.append(sentence)
            current_length = new_length

    if current:
        chunks.append(" ".join(current))

    return chunks


def _to_float32(audio) -> np.ndarray:
    """Convert model output to float32 NumPy array."""

    if hasattr(audio, "numpy"):
        return np.asarray(
            audio.numpy(),
            dtype=np.float32,
        )

    return np.asarray(
        audio,
        dtype=np.float32,
    )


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

    The model is protected by an asyncio lock so only one synthesis
    operation can use the MLX model at a time.

    Outputs 24kHz float32 mono audio.
    """

    def __init__(self, config: TTSConfig):
        self._config = config
        self._speaker: str = config.speaker
        self._language: str = config.language
        self._chunk_size: int = config.chunk_size

        self._model = None

        # Prevent multiple synthesis operations from using the same
        # MLX model concurrently.
        self._synthesis_lock = asyncio.Lock()

        self._load_model()

    # ------------------------------------------------------------------
    # Model lifecycle
    # ------------------------------------------------------------------

    def _load_model(self) -> None:
        """Load mlx-audio model."""

        from mlx_audio.tts.utils import load_model

        model_id = self._config.model_id or MLX_MODEL_ID

        logger.info("Loading MLX TTS (%s)", model_id)

        start = time.perf_counter()

        self._model = load_model(model_id)

        logger.info(
            "MLX TTS ready in %.1fs",
            time.perf_counter() - start,
        )

    def _clear_mlx_cache(self) -> None:
        """Clear MLX memory cache.

        This is deliberately called after individual text chunks rather
        than only after the complete input has finished.
        """

        try:
            mx.clear_cache()
        except Exception:
            logger.exception("Failed to clear MLX cache")

    def synthesize(self, text: str) -> TTSResult:
        """Synthesize speech from text.

        Long text is split into bounded chunks.

        This method is synchronous and protected against concurrent
        execution by the async streaming layer only. If this method is
        called directly from multiple threads, external synchronization
        should be used.
        """

        if self._model is None:
            raise RuntimeError("Model not loaded")

        start_time = time.perf_counter()

        chunks = _chunk_text(text)

        if not chunks:
            return TTSResult(
                audio=np.empty(0, dtype=np.float32),
                sample_rate=TARGET_SAMPLE_RATE,
                duration_ms=0.0,
                latency_ms=0.0,
            )

        all_audio: list[np.ndarray] = []

        try:
            for i, chunk_text in enumerate(chunks):
                logger.info(
                    "TTS generating batch chunk %d/%d (%d chars)",
                    i + 1,
                    len(chunks),
                    len(chunk_text),
                )

                for result in self._model.generate_custom_voice(
                    text=chunk_text,
                    speaker=self._speaker,
                    language=self._language,
                ):
                    audio_np = _to_float32(result.audio)

                    all_audio.append(audio_np)

                self._clear_mlx_cache()

            if not all_audio:
                audio_np = np.empty(
                    0,
                    dtype=np.float32,
                )
            elif len(all_audio) == 1:
                audio_np = all_audio[0]
            else:
                audio_np = np.concatenate(all_audio)

            duration_ms = (
                len(audio_np)
                / TARGET_SAMPLE_RATE
                * 1000
            )

            latency_ms = (
                time.perf_counter() - start_time
            ) * 1000

            return TTSResult(
                audio=audio_np,
                sample_rate=TARGET_SAMPLE_RATE,
                duration_ms=duration_ms,
                latency_ms=latency_ms,
            )

        finally:
            self._clear_mlx_cache()

    # ------------------------------------------------------------------
    # Streaming synthesis
    # ------------------------------------------------------------------

    async def synthesize_stream(
        self,
        text: str,
        chunk_size: int | None = None,
    ) -> AsyncIterator[bytes]:
        """Synthesize speech and stream audio chunks.

        Only one TTS generation is allowed at a time.

        Audio buffering is bounded so the producer cannot generate
        unlimited audio while the consumer is slow.

        Args:
            text:
                Text to convert to speech.

            chunk_size:
                Kept for API compatibility with the previous
                implementation. MLX generation uses MAX_CHUNK_CHARS.

        Yields:
            Binary float32 PCM audio chunks.
        """

        if self._model is None:
            raise RuntimeError("Model not loaded")

        # Prevent multiple requests from simultaneously using the same
        # Qwen/MLX model.
        async with self._synthesis_lock:
            logger.info("TTS synthesis lock acquired")

            try:
                async for chunk in self._stream_mlx(text):
                    yield chunk

            finally:
                logger.info("TTS synthesis lock released")

    async def _stream_mlx(
        self,
        text: str,
    ) -> AsyncIterator[bytes]:
        """Generate TTS with bounded buffering and backpressure.

        Architecture:

            text
              ↓
            chunks
              ↓
        MLX producer thread
              ↓
        bounded queue (max 2)
              ↓
        asyncio consumer
              ↓
        WebSocket/audio output

        The bounded queue is important because Apple Silicon uses
        unified memory for CPU + GPU/Metal workloads.
        """

        chunks = _chunk_text(text)

        if not chunks:
            return

        logger.info(
            "TTS text split into %d chunks",
            len(chunks),
        )

        # IMPORTANT:
        #
        # This must remain bounded.
        #
        # An unbounded queue allows the producer to keep generating audio
        # even when the WebSocket/audio consumer cannot keep up.
        #
        # On Apple Silicon this can create significant unified-memory
        # pressure because MLX/Metal and Python/NumPy share system memory.
        audio_queue: queue.Queue[bytes | None] = queue.Queue(
            maxsize=AUDIO_QUEUE_SIZE,
        )

        # Used to stop generation when the async consumer is cancelled
        # or the connection goes away.
        stop_event = threading.Event()

        def _produce() -> None:
            """Run MLX generation in a background thread."""

            try:
                for i, chunk_text in enumerate(chunks):
                    if stop_event.is_set():
                        logger.info(
                            "TTS generation cancelled before chunk %d",
                            i + 1,
                        )
                        break

                    logger.info(
                        "TTS generating chunk %d/%d (%d chars)",
                        i + 1,
                        len(chunks),
                        len(chunk_text),
                    )

                    try:
                        # Do NOT wrap this in list(...).
                        #
                        # Iterate over the generator directly so that
                        # results are processed immediately.
                        for result in self._model.generate_custom_voice(
                            text=chunk_text,
                            speaker=self._speaker,
                            language=self._language,
                        ):
                            if stop_event.is_set():
                                logger.info(
                                    "TTS generation cancelled during chunk %d",
                                    i + 1,
                                )
                                break

                            audio_np = _to_float32(
                                result.audio
                            )

                            logger.info(
                                "TTS chunk %d audio: %d samples",
                                i + 1,
                                len(audio_np),
                            )

                            # Convert to bytes before entering the queue.
                            #
                            # This moves the queue payload to ordinary
                            # Python memory and allows audio_np to be
                            # released immediately afterward.
                            audio_bytes = audio_np.tobytes()

                            del audio_np

                            # IMPORTANT:
                            #
                            # queue.put(), rather than put_nowait(),
                            # provides backpressure.
                            #
                            # If the consumer is slow and the queue is
                            # full, the producer waits instead of creating
                            # more audio and consuming more memory.
                            while not stop_event.is_set():
                                try:
                                    audio_queue.put(
                                        audio_bytes,
                                        timeout=0.25,
                                    )
                                    break
                                except queue.Full:
                                    continue

                            del audio_bytes

                            if stop_event.is_set():
                                break

                    finally:
                        # Clear the MLX cache after EACH text chunk,
                        # rather than waiting until the entire input has
                        # finished.
                        self._clear_mlx_cache()

                    logger.info(
                        "TTS chunk %d/%d completed",
                        i + 1,
                        len(chunks),
                    )

            except Exception as exc:
                logger.exception(
                    "TTS generation failed: %s",
                    exc,
                )

            finally:
                # Always notify the async consumer that generation has
                # finished.
                while True:
                    try:
                        audio_queue.put(
                            None,
                            timeout=0.25,
                        )
                        break
                    except queue.Full:
                        if stop_event.is_set():
                            # The consumer may no longer exist.
                            break

                self._clear_mlx_cache()

                logger.info("TTS producer stopped")

        loop = asyncio.get_running_loop()

        # Start the CPU/thread-side producer.
        producer_future = loop.run_in_executor(
            None,
            _produce,
        )

        try:
            while True:
                # queue.Queue is blocking, so move q.get() into the
                # executor instead of blocking the asyncio event loop.
                chunk = await loop.run_in_executor(
                    None,
                    audio_queue.get,
                )

                if chunk is None:
                    break

                yield chunk

        except asyncio.CancelledError:
            logger.info(
                "TTS stream cancelled by consumer"
            )

            # Tell the producer to stop at its next safe point.
            stop_event.set()

            raise

        finally:
            # Make cancellation explicit even if the async generator
            # exits for another reason.
            stop_event.set()

            # Wait for the producer thread to finish.
            try:
                await asyncio.wrap_future(producer_future)
            except Exception:
                logger.exception(
                    "TTS producer failed during cleanup"
                )

            self._clear_mlx_cache()

            logger.info("TTS stream cleanup completed")

    # ------------------------------------------------------------------
    # Cleanup
    # ------------------------------------------------------------------

    async def close(self) -> None:
        """Release model resources."""

        # Wait for any active synthesis operation to finish before
        # releasing the model.
        async with self._synthesis_lock:
            logger.info("Closing MLX TTS")
            self._model = None
            self._clear_mlx_cache()
            logger.info("MLX TTS closed")
