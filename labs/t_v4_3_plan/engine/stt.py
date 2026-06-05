"""Speech-to-Text using Faster-Whisper."""

from __future__ import annotations

import time
from dataclasses import dataclass

from config import STTConfig, get_device

try:
    import torch
    import torchaudio
except ImportError:
    torch = None  # type: ignore[assignment]
    torchaudio = None  # type: ignore[assignment]

try:
    from faster_whisper import WhisperModel
except ImportError:
    WhisperModel = None  # type: ignore[assignment,misc]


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
        self._model: WhisperModel | None = None
        self._resampler: torchaudio.transforms.Resample | None = None
        self._device: str = "cpu"
        self._initialized = False

        # Performance tracking
        self._total_transcriptions: int = 0
        self._total_time: float = 0.0

    def initialize(self) -> None:
        """Load Whisper model and create resampler."""
        if self._initialized:
            return

        if WhisperModel is None:
            raise ImportError("faster-whisper is required for SpeechToText")

        # Determine device
        self._device = (
            get_device() if self._config.device == "auto" else self._config.device
        )

        # Load model
        self._model = WhisperModel(
            self._config.model_size,
            device=self._device,
            compute_type=self._config.compute_type,
        )

        # Create resampler (24kHz → 16kHz)
        if torchaudio is not None:
            self._resampler = torchaudio.transforms.Resample(
                orig_freq=24000,
                new_freq=16000,
            )

        self._initialized = True

    def transcribe(self, audio: torch.Tensor) -> TranscriptionResult:
        """Transcribe 24kHz audio.

        Args:
            audio: Float32 tensor at 24kHz, mono.

        Returns:
            TranscriptionResult with text and metadata.
        """
        if not self._initialized:
            self.initialize()

        if self._model is None:
            raise RuntimeError("Whisper model not initialized")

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

        # Transcribe
        segments, info = self._model.transcribe(
            audio_np,
            language=self._config.language,
            beam_size=self._config.beam_size,
            vad_filter=True,
        )

        # Collect text
        text = " ".join(seg.text for seg in segments).strip()

        duration_ms = (time.perf_counter() - start_time) * 1000

        # Update stats
        self._total_transcriptions += 1
        self._total_time += duration_ms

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

    @property
    def is_initialized(self) -> bool:
        """Check if model is loaded."""
        return self._initialized

    @property
    def stats(self) -> dict:
        """Performance statistics."""
        avg_time = (
            self._total_time / self._total_transcriptions
            if self._total_transcriptions > 0
            else 0.0
        )
        return {
            "total_transcriptions": self._total_transcriptions,
            "total_time_ms": self._total_time,
            "avg_time_ms": avg_time,
        }
