"""Pydantic models for WebSocket message shapes."""

from __future__ import annotations

from enum import Enum
from typing import Annotated, Literal, Union

from pydantic import BaseModel, Field


class ErrorCode(str, Enum):
    """Machine-readable error codes sent to clients."""

    LLM_TIMEOUT = "llm_timeout"
    LLM_ERROR = "llm_error"
    STT_ERROR = "stt_error"
    TTS_ERROR = "tts_error"
    INTERNAL_ERROR = "internal_error"


class PartialTranscription(BaseModel):
    """Sent during speech with live transcription."""

    type: Literal["partial_transcription"] = "partial_transcription"
    text: str
    confidence: float
    latency_ms: float = 0.0


class FullTranscription(BaseModel):
    """Sent when speech ends with final transcription."""

    type: Literal["full_transcription"] = "full_transcription"
    text: str
    confidence: float
    latency_ms: float = 0.0


class ChunkResponse(BaseModel):
    """Streaming LLM text chunk."""

    type: Literal["chunk_response"] = "chunk_response"
    text: str
    done: bool = False
    latency_ms: float = 0.0


class FullResponse(BaseModel):
    """Complete LLM response with latency."""

    type: Literal["full_response"] = "full_response"
    text: str
    latency_ms: float
    done: bool = True


class AssistantText(BaseModel):
    """One word of Emma's speech, as she says it."""

    type: Literal["assistant_text"] = "assistant_text"
    text: str


class Speaking(BaseModel):
    """Emma is (true) or is not (false) producing sound."""

    type: Literal["speaking"] = "speaking"
    speaking: bool


class Interrupted(BaseModel):
    """Assistant was interrupted by user barge-in."""

    type: Literal["interrupted"] = "interrupted"
    latency_ms: float = 0.0


class ErrorMessage(BaseModel):
    """Error sent to client."""

    type: Literal["error"] = "error"
    code: ErrorCode
    message: str
    retryable: bool
    latency_ms: float = 0.0


class GrammarSuggestion(BaseModel):
    """A single grammar/vocabulary suggestion."""

    type: Literal["correction", "vocabulary", "tip"]
    original: str
    replacement: str
    explanation: str


class GrammarInsight(BaseModel):
    """Grammar analysis result for a user utterance."""

    type: Literal["grammar_insight"] = "grammar_insight"
    original: str
    corrected: str
    suggestions: list[GrammarSuggestion]
    latency_ms: float = 0.0


class Overloaded(BaseModel):
    """Server under pressure, dropping audio chunks."""

    type: Literal["overloaded"] = "overloaded"
    latency_ms: float = 0.0


class SessionReady(BaseModel):
    """Sent after WS auth + session creation to inform client of session ID."""

    type: Literal["session_ready"] = "session_ready"
    session_id: str
    latency_ms: float = 0.0


class CallWarning(BaseModel):
    """A call limit is `seconds_left` away. `reason` is time_limit or silence."""

    type: Literal["call_warning"] = "call_warning"
    reason: Literal["time_limit", "silence"]
    seconds_left: int


class CallWarningCleared(BaseModel):
    """The learner spoke during a silence warning."""

    type: Literal["call_warning_cleared"] = "call_warning_cleared"


class CallEnded(BaseModel):
    """The relay ended the call. `reason` is time_limit or silence."""

    type: Literal["call_ended"] = "call_ended"
    reason: Literal["time_limit", "silence"]


ServerMessage = Annotated[
    Union[
        PartialTranscription,
        FullTranscription,
        ChunkResponse,
        FullResponse,
        Interrupted,
        ErrorMessage,
        AssistantText,
        Speaking,
        GrammarInsight,
        Overloaded,
        SessionReady,
        CallWarning,
        CallWarningCleared,
        CallEnded,
    ],
    Field(discriminator="type"),
]
