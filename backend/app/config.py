"""Immutable configuration for the voice assistant."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class AudioConfig:
    """Audio capture settings."""

    sample_rate: int = 24000
    channels: int = 1
    dtype: str = "float32"


def _read_system_prompts():
    try:
        with open("prompts/teachers/emma.txt", "r", encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return ""


def _read_grammar_prompt():
    try:
        with open("prompts/grammar/analyze.txt", "r", encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return ""


@dataclass(frozen=True)
class LLMConfig:
    """LLM settings."""

    model_id: str = ""
    base_url: str = ""
    api_key: str = ""
    temperature: float = 0.8
    timeout_s: float = 30.0
    system_prompt: str = field(default_factory=_read_system_prompts)


@dataclass(frozen=True)
class GrammarConfig:
    """Grammar analysis settings."""

    enabled: bool = False
    model_id: str = ""
    temperature: float = 0.3
    timeout_s: float = 30.0
    system_prompt: str = field(default_factory=_read_grammar_prompt)


# Next to this file, not relative to the working directory.
_DUPLEX_PROMPT = str(Path(__file__).resolve().parent / "prompts/teachers/emma-duplex.txt")


@dataclass(frozen=True)
class DuplexConfig:
    """Model server relay settings (docs/specs/personaplex-integration.md section 5)."""

    host: str = "127.0.0.1"
    port: int = 4100
    voice: str = "VARF0"
    prompt_file: str = _DUPLEX_PROMPT
    connect_retries: int = 5
    connect_retry_s: float = 1.0
    ready_timeout_s: float = 30.0


@dataclass(frozen=True)
class CallLimitsConfig:
    """Call limits (docs/specs/personaplex-integration.md section 7)."""

    time_limit_s: float = 900.0
    silence_limit_s: float = 180.0
    warn_s: float = 60.0


@dataclass(frozen=True)
class AppConfig:
    """Root configuration."""

    audio: AudioConfig = field(default_factory=AudioConfig)
    llm: LLMConfig = field(default_factory=LLMConfig)
    grammar: GrammarConfig = field(default_factory=GrammarConfig)
    duplex: DuplexConfig = field(default_factory=DuplexConfig)
    call_limits: CallLimitsConfig = field(default_factory=CallLimitsConfig)
    host: str = "0.0.0.0"
    port: int = 4000
    cors_origins: list[str] = field(default_factory=lambda: ["*"])
    db_path: str = "dundie.db"


def validate_config(config: AppConfig) -> list[str]:
    """Validate config and return warnings."""
    warnings: list[str] = []

    if not config.llm.api_key:
        warnings.append("LLM_API_KEY not set — LLM calls will fail at runtime")

    if config.llm.timeout_s <= 0:
        warnings.append("LLM timeout must be positive")

    return warnings


def _parse_origins(raw: str) -> list[str]:
    """Parse comma-separated CORS origins string."""
    if raw.strip() == "*":
        return ["*"]
    return [o.strip() for o in raw.split(",") if o.strip()]


def get_config() -> AppConfig:
    """Build AppConfig from environment variables (.env file supported)."""
    from dotenv import load_dotenv

    load_dotenv()

    return AppConfig(
        host=os.environ.get("HOST", "0.0.0.0"),
        port=int(os.environ.get("PORT", "4000")),
        cors_origins=_parse_origins(os.environ.get("CORS_ORIGINS", "*")),
        db_path=os.environ.get("DB_PATH", "dundie.db"),
        llm=LLMConfig(
            api_key=os.environ.get("LLM_API_KEY", ""),
            base_url=os.environ.get("LLM_BASE_URL", "http://localhost:1234"),
            model_id=os.environ.get("LLM_MODEL_ID", "google/gemma-4-e2b"),
        ),
        duplex=DuplexConfig(
            host=os.environ.get("DUPLEX_HOST", "127.0.0.1"),
            port=int(os.environ.get("DUPLEX_PORT", "4100")),
            voice=os.environ.get("DUPLEX_VOICE", "VARF0"),
            prompt_file=os.environ.get("DUPLEX_PROMPT_FILE", _DUPLEX_PROMPT),
        ),
        call_limits=CallLimitsConfig(
            time_limit_s=float(os.environ.get("CALL_TIME_LIMIT_S", "900")),
            silence_limit_s=float(os.environ.get("CALL_SILENCE_LIMIT_S", "180")),
        ),
        grammar=GrammarConfig(
            enabled=os.environ.get("GRAMMAR_ENABLED", "false").lower() == "true",
            model_id=os.environ.get("GRAMMAR_MODEL_ID", ""),
        ),
    )
