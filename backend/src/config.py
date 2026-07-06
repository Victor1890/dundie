"""Immutable configuration for the voice assistant."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal, Union


@dataclass(frozen=True)
class AudioConfig:
    """Audio capture settings."""

    sample_rate: int = 24000
    channels: int = 1
    dtype: str = "float32"


@dataclass(frozen=True)
class SileroVADConfig:
    """Silero VAD settings (used when vad_type='silero')."""

    threshold: float = 0.65
    min_speech_ms: int = 100
    min_silence_ms: int = 400
    echo_cooldown_ms: int = 500
    pre_roll_chunks: int = 3


@dataclass(frozen=True)
class RMSVADConfig:
    """Voice Activity Detection settings."""

    threshold: float = 800
    max_phrase_chunks: int = 150
    min_silence_chunks: int = 5
    pre_roll_chunks: int = 3
    sample_rate: int = 16000
    echo_cooldown_ms: int = 150


@dataclass(frozen=True)
class STTConfig:
    """Speech-to-Text settings."""

    model_size: str = "base"
    device: str = "auto"
    language: str = "en"
    beam_size: int = 1
    partial_interval_ms: int = 800
    enable_partial: bool = True


@dataclass(frozen=True)
class EchoCancellerConfig:
    """Echo cancellation settings."""

    buffer_ms: int = 1000
    similarity_threshold: float = 0.6
    enabled: bool = True


def _read_system_prompts():
    try:
        with open("prompts/teachers/emma.txt", "r", encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return ""

@dataclass(frozen=True)
class LLMConfig:
    """LLM settings."""

    provider: str = "openai"
    model_id: str = "google/gemma-4-e2b"
    base_url: str = "http://localhost:1234"
    api_key: str = "lm-studio-api-key"
    temperature: float = 0.8
    timeout_s: float = 30.0
    system_prompt: str = field(default_factory=_read_system_prompts)

@dataclass(frozen=True)
class TTSConfig:
    """Text-to-Speech settings (Qwen3-TTS 0.6B CustomVoice)."""

    sample_rate: int = 24000
    max_audio_length_ms: int = 8000
    temperature: float = 0.8
    top_k: int = 50
    model_id: str = "Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice"
    language: str = "English"
    speaker: str = "Serena"
    chunk_size: int = 8


@dataclass(frozen=True)
class LatencyConfig:
    """Latency targets in milliseconds."""

    vad_ms: int = 50
    stt_ms: int = 400
    llm_ms: int = 300
    tts_ms: int = 300
    total_ms: int = 1000


@dataclass(frozen=True)
class AppConfig:
    """Root configuration."""

    vad_type: Literal["rms", "silero"] = "silero"
    audio: AudioConfig = field(default_factory=AudioConfig)
    stt: STTConfig = field(default_factory=STTConfig)
    vad: Union[SileroVADConfig, RMSVADConfig] = field(default_factory=RMSVADConfig)
    llm: LLMConfig = field(default_factory=LLMConfig)
    tts: TTSConfig = field(default_factory=TTSConfig)
    echo: EchoCancellerConfig = field(default_factory=EchoCancellerConfig)
    latency: LatencyConfig = field(default_factory=LatencyConfig)
    host: str = "0.0.0.0"
    port: int = 4000


def get_device() -> str:
    """Auto-detect best available device."""
    try:
        import torch

        if torch.cuda.is_available():
            return "cuda"
    except ImportError:
        pass
    return "cpu"


def validate_config(config: AppConfig) -> list[str]:
    """Validate config and return warnings."""
    warnings: list[str] = []

    try:
        import torch

        if config.stt.device == "auto" and not torch.cuda.is_available():
            warnings.append("CUDA unavailable, STT will use CPU (slower)")
    except ImportError:
        if config.stt.device == "auto":
            warnings.append("torch not installed, STT will use CPU")

    if config.llm.timeout_s <= 0:
        warnings.append("LLM timeout must be positive")

    return warnings
