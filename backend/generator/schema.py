
from dataclasses import dataclass
from pydantic import BaseModel
import torch

@dataclass
class Segment:
    speaker: int
    text: str
    audio: torch.Tensor

class LMStudioPayload(BaseModel):
    url: str
    model: str
