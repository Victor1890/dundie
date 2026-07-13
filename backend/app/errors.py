"""Structured error taxonomy for the voice assistant."""

from __future__ import annotations

from enum import Enum


class ErrorCode(str, Enum):
    """Machine-readable error codes sent to clients."""

    LLM_TIMEOUT = "llm_timeout"
    LLM_ERROR = "llm_error"
    STT_ERROR = "stt_error"
    TTS_ERROR = "tts_error"
    INTERNAL_ERROR = "internal_error"
