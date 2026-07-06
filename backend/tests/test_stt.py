"""Test STT engine with a real audio file."""

import os
import sys

import soundfile as sf
import torch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from config import STTConfig
from engine.stt import SpeechToText

AUDIO_FILE = os.path.join(
    os.path.dirname(__file__), "..", "..", "recordings", "voice_avatar_session_id.wav"
)

SAMPLE_RATE = 16000


def load_audio(path: str) -> torch.Tensor:
    """Load audio file and return as float32 tensor."""
    audio, sr = sf.read(path, dtype="float32")
    print(f"Loaded: {path}")
    print(f"  Sample rate: {sr} Hz")
    print(f"  Duration: {len(audio) / sr:.2f}s")
    print(f"  Samples: {len(audio)}")
    if audio.ndim > 1:
        audio = audio.mean(axis=1)
    return torch.from_numpy(audio)


def test_stt(audio: torch.Tensor):
    """Transcribe audio and print results."""
    print("\nInitializing STT (this may take a moment to load model)...\n")

    cfg = STTConfig(device="cuda")
    stt = SpeechToText(cfg)

    # STT expects 24kHz, but our file is 16kHz — resample up
    resampler = torch.nn.functional.interpolate(
        audio.unsqueeze(0).unsqueeze(0),
        size=int(len(audio) * 24000 / SAMPLE_RATE),
        mode="linear",
        align_corners=False,
    ).squeeze()

    print(
        f"Resampled to 24kHz: {len(resampler)} samples ({len(resampler) / 24000:.2f}s)\n"
    )

    result = stt.transcribe(resampler)

    print("Transcription result:")
    print(f'  Text:       "{result.text}"')
    print(f"  Language:   {result.language}")
    print(f"  Confidence: {result.confidence:.4f}")
    print(f"  Device:     {cfg.device}")
    print(f"  STT time:   {result.duration_ms:.0f}ms")
    print(f"  Audio dur:  {result.audio_duration_ms:.0f}ms")
    print(f"  RTF:        {result.duration_ms / result.audio_duration_ms:.2f}x")


if __name__ == "__main__":
    audio = load_audio(AUDIO_FILE)
    test_stt(audio)
