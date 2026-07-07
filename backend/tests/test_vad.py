"""Test Silero VAD engine with a real audio file.

Run: python tests/test_vad.py
"""

import os
import sys

import soundfile as sf
import torch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from config import SileroVADConfig
from engine.protocols import SpeechState
from engine.silero_vad import VADEngine

AUDIO_FILE = os.path.join(
    os.path.dirname(__file__), "..", "..", "recordings", "voice_avatar_session_id.wav"
)

CHUNK_SIZE = 768  # samples per chunk at 24kHz (32ms)
INPUT_SAMPLE_RATE = 24000


def load_audio(path: str) -> tuple[torch.Tensor, int]:
    """Load audio file and resample to 24kHz if needed."""
    audio, sr = sf.read(path, dtype="float32")
    if audio.ndim > 1:
        audio = audio.mean(axis=1)
    audio = torch.from_numpy(audio)

    if sr != INPUT_SAMPLE_RATE:
        import torchaudio

        audio = audio.unsqueeze(0)
        audio = torchaudio.functional.resample(audio, sr, INPUT_SAMPLE_RATE)
        audio = audio.squeeze()
        print(f"  Resampled: {sr}Hz -> {INPUT_SAMPLE_RATE}Hz")

    return audio, INPUT_SAMPLE_RATE


def test_silero_vad(audio: torch.Tensor) -> dict:
    """Test Silero VAD and return results."""
    config = SileroVADConfig()
    vad = VADEngine(config)

    events = []
    speech_chunks = 0
    total_chunks = (len(audio) + CHUNK_SIZE - 1) // CHUNK_SIZE

    print(f"\n{'='*60}")
    print("SILERO VAD")
    print(f"{'='*60}")
    print(f"  Threshold: {config.threshold}")
    print(f"  Min silence ms: {config.min_silence_ms}")
    print(f"  Pre-roll chunks: {config.pre_roll_chunks}")
    print(f"  Processing {total_chunks} chunks...")

    for i in range(0, len(audio), CHUNK_SIZE):
        chunk = audio[i : i + CHUNK_SIZE]
        if len(chunk) < CHUNK_SIZE:
            chunk = torch.nn.functional.pad(chunk, (0, CHUNK_SIZE - len(chunk)))

        result = vad.process(chunk)
        ts = i / INPUT_SAMPLE_RATE

        if result.state == SpeechState.JUST_STARTED:
            events.append((ts, "START", result.confidence))
        elif result.state == SpeechState.JUST_ENDED:
            events.append((ts, "END", result.confidence))

        if result.is_speech:
            speech_chunks += 1

    return {
        "name": "Silero",
        "events": events,
        "speech_chunks": speech_chunks,
        "total_chunks": total_chunks,
    }


def print_results(result: dict):
    """Print results for a single VAD implementation."""
    events = result["events"]
    starts = sum(1 for _, s, _ in events if s == "START")
    ends = sum(1 for _, s, _ in events if s == "END")

    print(f"\n  Events detected:")
    if not events:
        print("    (none)")
    for ts, state, conf in events:
        label = "SPEECH START" if state == "START" else "SPEECH END"
        print(f"    {ts:6.2f}s  {label}  (confidence: {conf:.4f})")

    print(f"\n  Summary:")
    print(f"    Phrases:       {starts}")
    print(f"    START events:  {starts}")
    print(f"    END events:    {ends}")
    print(f"    Balanced:      {'Yes' if starts == ends else 'No'}")
    print(f"    Speech chunks: {result['speech_chunks']}/{result['total_chunks']}")
    print(
        f"    Speech ratio:  {result['speech_chunks'] / result['total_chunks'] * 100:.1f}%"
    )

    if starts > 0 and starts > ends:
        print(f"\n    NOTE: {starts - ends} phrase(s) started but file ends before silence.")


if __name__ == "__main__":
    print(f"Loading: {AUDIO_FILE}")
    audio, sr = load_audio(AUDIO_FILE)
    print(
        f"  Sample rate: {sr}Hz | Duration: {len(audio)/sr:.2f}s | Samples: {len(audio)}"
    )

    silero_result = test_silero_vad(audio)
    print_results(silero_result)
