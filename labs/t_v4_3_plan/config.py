"""Immutable configuration for the voice assistant."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class AudioConfig:
    """Audio capture settings."""

    sample_rate: int = 24000
    channels: int = 1
    dtype: str = "float32"


@dataclass(frozen=True)
class VADConfig:
    """Voice Activity Detection settings."""

    threshold: float = 0.65
    min_speech_ms: int = 200
    min_silence_ms: int = 350
    sample_rate: int = 16000  # Silero native rate
    min_audio_energy: float = 0.02
    echo_cooldown_ms: int = 150


@dataclass(frozen=True)
class STTConfig:
    """Speech-to-Text settings."""

    model_size: str = "large-v3-turbo"
    device: str = "auto"
    compute_type: str = "float16"
    language: str = "en"
    beam_size: int = 1


@dataclass(frozen=True)
class LLMConfig:
    """LLM settings."""

    provider: str = "ollama"
    model_id: str = "llama3.2:3b"
    base_url: str = "http://localhost:11434"
    max_new_tokens: int = 150
    temperature: float = 0.8
    timeout_s: float = 3.0
    system_prompt: str = (
        "You are a helpful conversational assistant. "
        "Respond naturally in 1-2 sentences. "
        "Use contractions and speak casually."
    )


@dataclass(frozen=True)
class LatencyConfig:
    """Latency targets in milliseconds."""

    vad_ms: int = 50
    stt_ms: int = 400
    llm_ms: int = 300
    total_ms: int = 800


@dataclass(frozen=True)
class AppConfig:
    """Root configuration."""

    audio: AudioConfig = field(default_factory=AudioConfig)
    vad: VADConfig = field(default_factory=VADConfig)
    stt: STTConfig = field(default_factory=STTConfig)
    llm: LLMConfig = field(default_factory=LLMConfig)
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
