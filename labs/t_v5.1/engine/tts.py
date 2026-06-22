"""Text-to-Speech using Qwen3-TTS 0.6B CustomVoice.

Outputs 24kHz float32 PCM audio. Loads the model once and generates speech
using the Qwen3TTSModel API.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import AsyncIterator
from dataclasses import dataclass

import numpy as np
import torch


@dataclass(frozen=True)
class TTSResult:
    """Result of TTS processing."""

    audio: np.ndarray
    sample_rate: int
    duration_ms: float
    latency_ms: float


class TextToSpeech:
    """Qwen3-TTS 0.6B CustomVoice TTS backend.

    Generates speech using a preset speaker voice.
    Outputs 24kHz float32 mono audio.
    """

    TARGET_SAMPLE_RATE = 24000

    def __init__(self, config: object) -> None:
        self._config = config
        self._model = None
        self._model_sr: int = 0
        self._lock = asyncio.Lock()
        self._load_model()

    def _load_model(self) -> None:
        if self._model is not None:
            return

        from qwen_tts import Qwen3TTSModel

        model_id = getattr(
            self._config, "model_id", "Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice"
        )
        device = "cuda" if torch.cuda.is_available() else "cpu"
        dtype = torch.bfloat16 if device == "cuda" else torch.float32

        print(f"  Loading Qwen3-TTS ({model_id}, device={device})...")
        start = time.time()

        load_kwargs = dict(
            device_map=f"{device}:0" if device == "cuda" else "cpu",
            dtype=dtype,
            # attn_implementation="flash_attention_2",
            attn_implementation="sdpa"
        )

        self._model = Qwen3TTSModel.from_pretrained(model_id, **load_kwargs)

        elapsed = time.time() - start
        print(f"  Qwen3-TTS ready in {elapsed:.1f}s")

    def _resample_if_needed(self, audio: np.ndarray, src_sr: int) -> np.ndarray:
        """Resample audio to TARGET_SAMPLE_RATE if needed."""
        if src_sr == self.TARGET_SAMPLE_RATE:
            return audio
        import librosa

        audio = librosa.resample(
            audio, orig_sr=src_sr, target_sr=self.TARGET_SAMPLE_RATE
        )
        return audio

    def synthesize(self, text: str) -> TTSResult:
        """Synthesize speech from text (batch).

        Args:
            text: Text to convert to speech.

        Returns:
            TTSResult with audio waveform and metadata.
        """

        if not self._model:
            raise RuntimeError("Model not loaded")

        start_time = time.perf_counter()

        speaker = getattr(self._config, "speaker", "Ryan")
        language = getattr(self._config, "language", "English")

        wavs, sr = self._model.generate_custom_voice(
            text=text,
            language=language,
            speaker=speaker,
        )

        audio = wavs[0].astype(np.float32)
        audio = self._resample_if_needed(audio, sr)

        duration_ms = (len(audio) / self.TARGET_SAMPLE_RATE) * 1000
        latency_ms = (time.perf_counter() - start_time) * 1000

        return TTSResult(
            audio=audio,
            sample_rate=self.TARGET_SAMPLE_RATE,
            duration_ms=duration_ms,
            latency_ms=latency_ms,
        )

    async def synthesize_stream(
        self,
        text: str,
        chunk_size: int = 4800,
    ) -> AsyncIterator[bytes]:
        """Synthesize speech and stream audio chunks.

        Generates full audio then yields chunks for streaming.

        Args:
            text: Text to convert to speech.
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
        self._model = None
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
