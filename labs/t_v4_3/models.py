from collections import deque

from pydantic import BaseModel, Field, ConfigDict


class VADState(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    state: str = "WAITING"
    phrase_id: int = 0
    silence_counter: int = 0
    current_phrase: bytearray = Field(default_factory=bytearray)
    pre_roll: deque = Field(default_factory=lambda: deque(maxlen=3))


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
