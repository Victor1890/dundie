"""Pydantic models for WebSocket message shapes."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class FullTranscription(BaseModel):
    """Sent when speech ends with final transcription."""

    type: Literal["full_transcription"] = "full_transcription"
    text: str
    confidence: float
    latency_ms: float = 0.0


class FullResponse(BaseModel):
    """Complete LLM response with latency."""

    type: Literal["full_response"] = "full_response"
    text: str
    latency_ms: float
    done: bool = True


class AssistantText(BaseModel):
    """A piece of Eimy's speech, as she says it. A leading space starts a new word."""

    type: Literal["assistant_text"] = "assistant_text"
    text: str


class Speaking(BaseModel):
    """Eimy is (true) or is not (false) producing sound."""

    type: Literal["speaking"] = "speaking"
    speaking: bool


class ErrorMessage(BaseModel):
    """Error sent to client."""

    type: Literal["error"] = "error"
    code: Literal["internal_error"] = "internal_error"
    message: str
    retryable: bool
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
