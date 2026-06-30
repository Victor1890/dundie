"""Text-to-Speech with dual backend: FasterQwen3TTS (CUDA) / Qwen3TTS (fallback).

Outputs 24kHz float32 PCM audio.

On NVIDIA GPUs: uses faster-qwen3-tts with CUDA graph capture for true streaming
(TTFA ~150-700ms depending on GPU).

On Apple Silicon / CPU: falls back to qwen-tts with batch synthesis.
"""

from __future__ import annotations

import asyncio
import queue
import time
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any

import numpy as np
import torch
from utils import is_apple_silicon

TARGET_SAMPLE_RATE = 24000


@dataclass(frozen=True)
class TTSResult:
    """Result of TTS processing."""

    audio: np.ndarray
    sample_rate: int
    duration_ms: float
    latency_ms: float


class TextToSpeech:
    """Dual-backend TTS: FasterQwen3TTS on CUDA, Qwen3TTS on Apple M4 / CPU.

    Generates speech using a preset speaker voice.
    Outputs 24kHz float32 mono audio.
    """

    def __init__(self, config: object):
        self._config = config
        self._speaker: str = getattr(config, "speaker", "Serena")
        self._language: str = getattr(config, "language", "English")
        self._chunk_size: int = getattr(config, "chunk_size", 8)
        self._model: Any = None
        self._backend: str = "none"
        self._load_model()

    def _load_model(self):
        """Load TTS model: try faster-qwen3-tts on CUDA, fall back to qwen-tts."""
        model_id = getattr(
            self._config, "model_id", "Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice"
        )

        if torch.cuda.is_available():
            try:
                self._load_faster(model_id)
                return
            except (ImportError, ValueError, Exception) as e:
                print(f"  faster-qwen3-tts unavailable ({e}), falling back to qwen-tts")

        self._load_qwen(model_id)

    def _load_faster(self, model_id: str):
        """Load faster-qwen3-tts with CUDA graph acceleration."""
        from faster_qwen3_tts import FasterQwen3TTS

        print(f"  Loading FasterQwen3TTS ({model_id}, cuda)...")
        start = time.time()

        self._model = FasterQwen3TTS.from_pretrained(
            model_id,
            device="cuda",
            dtype=torch.bfloat16,
            attn_implementation="sdpa"
        )

        self._backend = "faster"
        print(f"  FasterQwen3TTS ready in {time.time() - start:.1f}s")

    def _load_qwen(self, model_id: str):
        """Load qwen-tts (fallback for Apple M4 / CPU)."""
        from qwen_tts import Qwen3TTSModel

        device = "cuda" if torch.cuda.is_available() else "cpu"
        dtype = torch.bfloat16 if device == "cuda" else torch.float32

        print(f"  Loading Qwen3-TTS ({model_id}, device={device})...")
        start = time.time()

        self._model = Qwen3TTSModel.from_pretrained(
            model_id,
            device_map=f"{device}:0" if device == "cuda" else "cpu",
            dtype=dtype,
            attn_implementation="sdpa" if is_apple_silicon() else "flash_attention_2",
        )

        self._backend = "qwen"
        print(f"  Qwen3-TTS ready in {time.time() - start:.1f}s")

    def _resample_if_needed(self, audio: np.ndarray, src_sr: int) -> np.ndarray:
        """Resample audio to TARGET_SAMPLE_RATE if needed."""
        if src_sr == TARGET_SAMPLE_RATE:
            return audio
        import librosa

        return librosa.resample(audio, orig_sr=src_sr, target_sr=TARGET_SAMPLE_RATE)

    def _to_float32(self, audio: Any) -> np.ndarray:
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

        if self._backend == "faster":
            audio_np, sr = self._synthesize_faster(text)
        else:
            audio_np, sr = self._synthesize_qwen(text)

        audio_np = self._resample_if_needed(audio_np, sr)

        duration_ms = (len(audio_np) / TARGET_SAMPLE_RATE) * 1000
        latency_ms = (time.perf_counter() - start_time) * 1000

        return TTSResult(
            audio=audio_np,
            sample_rate=TARGET_SAMPLE_RATE,
            duration_ms=duration_ms,
            latency_ms=latency_ms,
        )

    def _synthesize_faster(self, text: str) -> tuple[np.ndarray, int]:
        """Batch synthesis via faster-qwen3-tts."""
        audio_list, sr = self._model.generate_custom_voice(
            text=text,
            speaker=self._speaker,
            language=self._language,
        )
        audio_np = self._to_float32(audio_list[0])
        return audio_np, sr

    def _synthesize_qwen(self, text: str) -> tuple[np.ndarray, int]:
        """Batch synthesis via qwen-tts (fallback)."""
        wavs, sr = self._model.generate_custom_voice(
            text=text,
            language=self._language,
            speaker=self._speaker,
        )
        audio_np = self._to_float32(wavs[0])
        return audio_np, sr

    # ------------------------------------------------------------------
    # Streaming synthesis
    # ------------------------------------------------------------------

    async def synthesize_stream(
        self,
        text: str,
        chunk_size: int | None = None,
    ) -> AsyncIterator[bytes]:
        """Synthesize speech and stream audio chunks.

        On CUDA (faster backend): true streaming — audio chunks are yielded
        as they are generated, giving low TTFA (~150-700ms).

        On Apple M4 / CPU (qwen fallback): generates full audio first,
        then yields fixed-size chunks.

        Args:
            text: Text to convert to speech.
            chunk_size: Codec steps per chunk for faster backend (default from config).
                        Ignored on qwen fallback (uses fixed 4800 samples = 200ms).

        Yields:
            Binary audio chunks (float32 PCM).
        """
        if self._model is None:
            raise RuntimeError("Model not loaded")

        if self._backend == "faster":
            async for chunk in self._stream_faster(text, chunk_size or self._chunk_size):
                yield chunk
        else:
            async for chunk in self._stream_qwen(text):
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

    async def _stream_qwen(self, text: str) -> AsyncIterator[bytes]:
        """Batch synthesis then chunked delivery (qwen-tts fallback)."""
        result = await asyncio.to_thread(self.synthesize, text)
        audio = result.audio
        chunk_samples = 4800  # 200ms at 24kHz

        for i in range(0, len(audio), chunk_samples):
            yield audio[i : i + chunk_samples].astype(np.float32).tobytes()

    # ------------------------------------------------------------------
    # Cleanup
    # ------------------------------------------------------------------

    async def close(self):
        """Release model resources."""
        self._model = None
        self._backend = "none"
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
