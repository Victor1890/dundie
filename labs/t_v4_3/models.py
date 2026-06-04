"""Shared Pydantic data models used across multiple modules."""

from collections import deque
from typing import Optional

from pydantic import BaseModel, Field, ConfigDict


class VADState(BaseModel):
    """Mutable VAD state carried across audio chunks."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    state: str = "WAITING"
    phrase_id: int = 0
    silence_counter: int = 0
    current_phrase: bytearray = Field(default_factory=bytearray)
    pre_roll: deque = Field(default_factory=lambda: deque(maxlen=3))
    frame_buffer: bytearray = Field(default_factory=bytearray)


class TranscriptionPayload(BaseModel):
    type: str = "transcription"
    text: str


class InterruptPayload(BaseModel):
    type: str = "interrupt_clear"


class AudioChunkPayload(BaseModel):
    """Binary audio chunk sent over WebSocket."""
    type: str = "audio_chunk"
    sample_rate: int = 24000
    format: str = "pcm_int16"


class AudioEndPayload(BaseModel):
    """Signals end of audio stream."""
    type: str = "audio_end"


class WhisperConfig(BaseModel):
    model_name: str = "base"
    device: str = "cpu"
    compute_type: str = "int8"
    language: str = "en"
    beam_size: int = 1
    temperature: float = 0.0
    without_timestamps: bool = True
    condition_on_previous_text: bool = False
    vad_filter: bool = False


class MimiConfig(BaseModel):
    """Configuration for Mimi neural audio codec."""
    device: str = "cpu"
    num_codebooks: int = 32
    sample_rate: int = 24000


class SessionState(BaseModel):
    """Shared mutable state across the three session coroutines."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    active: bool = True
    is_generating: bool = False
    interrupt_flag: object = None  # asyncio.Event — set in model_post_init

    def model_post_init(self, __context: object) -> None:
        import asyncio
        if self.interrupt_flag is None:
            self.interrupt_flag = asyncio.Event()
