"""Speech-to-Text using Faster-Whisper."""

from __future__ import annotations

import time
from dataclasses import dataclass

import torch
import torchaudio
import numpy as np
from config import STTConfig
from faster_whisper import WhisperModel


@dataclass(frozen=True)
class TranscriptionResult:
    """Result of STT processing."""

    text: str
    language: str
    confidence: float
    duration_ms: float
    audio_duration_ms: float


class SpeechToText:
    """Faster-Whisper STT with resampling.

    Processes 24kHz audio, resamples to 16kHz, and transcribes.
    Pre-creates resampler in initialize() for reuse.
    """

    def __init__(self, config: STTConfig) -> None:
        self._config = config
        self._device = self._config.device

        # Auto-detect compute_type: float16 only works on CUDA
        compute_type = "float16" if self._device == "cuda" else "int8"

        self._resampler = torchaudio.transforms.Resample(
            orig_freq=24000,
            new_freq=16000,
        )
        self._model = WhisperModel(
            self._config.model_size,
            device=self._device,
            compute_type=compute_type,
        )

    def transcribe(self, audio: torch.Tensor) -> TranscriptionResult:
        """Transcribe 24kHz audio.

        Args:
            audio: Float32 tensor at 24kHz, mono.

        Returns:
            TranscriptionResult with text and metadata.
        """
        start_time = time.perf_counter()

        # Ensure correct format
        if audio.dtype != torch.float32:
            audio = audio.float()
        if audio.dim() > 1:
            audio = audio.squeeze()

        # Calculate original audio duration
        audio_duration_ms = (len(audio) / 24000) * 1000

        # Resample 24kHz → 16kHz for Whisper
        if self._resampler is not None:
            audio_16k = self._resampler(audio.unsqueeze(0)).squeeze(0)
        else:
            # Fallback: manual resampling
            audio_16k = self._resample_manual(audio, 24000, 16000)

        # Convert to numpy for faster-whisper
        audio_np = audio_16k.cpu().numpy()

        # Sanitize: clamp to [-1, 1] and replace NaN/Inf
        audio_np = np.clip(np.nan_to_num(audio_np, nan=0.0, posinf=1.0, neginf=-1.0), -1.0, 1.0)

        # Transcribe
        segments, info = self._model.transcribe(
            audio_np,
            language=self._config.language,
            beam_size=self._config.beam_size
        )

        # Collect text
        text = " ".join(seg.text for seg in segments).strip()

        duration_ms = (time.perf_counter() - start_time) * 1000

        return TranscriptionResult(
            text=text,
            language=info.language,
            confidence=info.language_probability,
            duration_ms=duration_ms,
            audio_duration_ms=audio_duration_ms,
        )

    def transcribe_partial(self, audio: torch.Tensor) -> TranscriptionResult:
        """Fast partial transcription during speech.

        Uses beam_size=1, vad_filter=True, and no word timestamps
        for speed. Lower accuracy is acceptable for partial display.

        Args:
            audio: Float32 tensor at 24kHz, mono.

        Returns:
            TranscriptionResult with partial text and metadata.
        """
        start_time = time.perf_counter()

        if audio.dtype != torch.float32:
            audio = audio.float()
        if audio.dim() > 1:
            audio = audio.squeeze()

        audio_duration_ms = (len(audio) / 24000) * 1000

        if self._resampler is not None:
            audio_16k = self._resampler(audio.unsqueeze(0)).squeeze(0)
        else:
            audio_16k = self._resample_manual(audio, 24000, 16000)

        audio_np = audio_16k.cpu().numpy()
        audio_np = np.clip(np.nan_to_num(audio_np, nan=0.0, posinf=1.0, neginf=-1.0), -1.0, 1.0)

        segments, info = self._model.transcribe(
            audio_np,
            language=self._config.language,
            beam_size=1,
            vad_filter=True,
            vad_parameters=dict(min_silence_duration_ms=300),
            word_timestamps=False,
            condition_on_previous_text=True,
        )

        text = " ".join(seg.text for seg in segments).strip()
        duration_ms = (time.perf_counter() - start_time) * 1000

        return TranscriptionResult(
            text=text,
            language=info.language,
            confidence=info.language_probability,
            duration_ms=duration_ms,
            audio_duration_ms=audio_duration_ms,
        )

    @staticmethod
    def _resample_manual(
        audio: torch.Tensor, orig_sr: int, target_sr: int
    ) -> torch.Tensor:
        """Manual resampling using linear interpolation."""
        if orig_sr == target_sr:
            return audio

        ratio = target_sr / orig_sr
        new_length = int(len(audio) * ratio)
        indices = torch.linspace(0, len(audio) - 1, new_length)
        return torch.interp(
            indices, torch.arange(len(audio).float(), device=audio.device), audio
        )
