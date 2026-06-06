"""Test VAD engine with a real audio file."""

import os
import sys

import soundfile as sf
import torch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from config import VADConfig
from engine.vad import SpeechState, VADEngine

AUDIO_FILE = os.path.join(
    os.path.dirname(__file__), "..", "..", "recordings", "voice_avatar_session_id.wav"
)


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


def test_vad(audio: torch.Tensor, sample_rate: int):
    """Run VAD on audio and print results."""
    vad = VADEngine(VADConfig())

    chunk_size = 768  # 32ms at 24kHz, or ~48ms at 16kHz
    total_chunks = (len(audio) + chunk_size - 1) // chunk_size

    print(f"\nProcessing {total_chunks} chunks ({chunk_size} samples each)...\n")

    speech_chunks = 0
    events = []

    for i in range(0, len(audio), chunk_size):
        chunk = audio[i : i + chunk_size]
        if len(chunk) < chunk_size:
            chunk = torch.nn.functional.pad(chunk, (0, chunk_size - len(chunk)))

        result = vad.process(chunk)

        if result.state in (SpeechState.JUST_STARTED, SpeechState.JUST_ENDED):
            chunk_idx = i // chunk_size
            timestamp = chunk_idx * (chunk_size / sample_rate)
            events.append((timestamp, result.state, result.confidence))

        if result.is_speech:
            speech_chunks += 1

    print("Events detected:")
    if not events:
        print("  (none)")
    for ts, state, rms in events:
        label = "SPEECH START" if state == SpeechState.JUST_STARTED else "SPEECH END"
        print(f"  {ts:6.2f}s  {label}  (RMS: {rms:.0f})")

    print(f"\nSummary:")
    print(f"  Speech chunks: {speech_chunks}/{total_chunks}")
    print(f"  Speech ratio:  {speech_chunks / total_chunks * 100:.1f}%")
    print(f"  Events:        {len(events)}")

    has_start = any(s == SpeechState.JUST_STARTED for _, s, _ in events)
    has_end = any(s == SpeechState.JUST_ENDED for _, s, _ in events)
    if has_start and not has_end:
        print("\n  NOTE: Speech starts but file ends before silence threshold.")
        print("        JUST_ENDED will trigger in real-time streaming.")


if __name__ == "__main__":
    audio, sr = sf.read(AUDIO_FILE, dtype="float32")
    if audio.ndim > 1:
        audio = audio.mean(axis=1)
    audio = torch.from_numpy(audio)
    print(f"Loaded: {AUDIO_FILE}")
    print(f"  Sample rate: {sr} Hz | Duration: {len(audio) / sr:.2f}s")
    test_vad(audio, sr)
