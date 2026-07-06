"""Test TTS engine with dual backend (FasterQwen3TTS / Qwen3TTS).

Tests both blocking and streaming synthesis with TTFA measurement.
Run: python test/test_tts.py
"""

import asyncio
import os
import sys
import time
import wave

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from config import TTSConfig
from engine.tts import TextToSpeech

SAMPLE_RATE = 24000
OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "tts_audio_raw")

TEST_PROMPTS = [
    "Hello, how are you today?",
    "The weather is beautiful outside.",
]


def save_wav(audio: np.ndarray, path: str, sample_rate: int = SAMPLE_RATE) -> None:
    """Save float32 audio as WAV file."""
    audio_int16 = (audio * 32767).clip(-32768, 32767).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(audio_int16.tobytes())


def test_synthesize(tts: TextToSpeech, text: str):
    """Test blocking synthesis."""
    print("\n--- synthesize() ---")
    print(f'  Prompt: "{text}"')

    start = time.perf_counter()
    result = tts.synthesize(text)
    latency_ms = (time.perf_counter() - start) * 1000

    print(f"  Audio:     {len(result.audio)} samples ({result.duration_ms:.0f}ms)")
    print(f"  Rate:      {result.sample_rate}Hz")
    print(f"  Latency:   {latency_ms:.0f}ms")
    print(f"  RTF:       {latency_ms / result.duration_ms:.2f}x")
    print(f"  Max amp:   {np.abs(result.audio).max():.4f}")

    return result


async def test_synthesize_stream(tts: TextToSpeech, text: str):
    """Test streaming synthesis with TTFA measurement."""
    print("\n--- synthesize_stream() ---")
    print(f'  Prompt: "{text}"')

    chunks = []
    total_bytes = 0
    first_chunk_time = None

    start = time.perf_counter()
    async for chunk in tts.synthesize_stream(text):
        if first_chunk_time is None:
            first_chunk_time = (time.perf_counter() - start) * 1000
        chunks.append(chunk)
        total_bytes += len(chunk)

    latency_ms = (time.perf_counter() - start) * 1000
    total_samples = total_bytes // 4  # float32 = 4 bytes
    duration_ms = (total_samples / SAMPLE_RATE) * 1000

    print(f"  Backend:   {tts._backend}")
    print(f"  Chunks:    {len(chunks)}")
    print(f"  Audio:     {total_samples} samples ({duration_ms:.0f}ms)")
    print(f"  TTFA:      {first_chunk_time:.0f}ms (time to first audio chunk)")
    print(f"  Latency:   {latency_ms:.0f}ms (total)")
    print(f"  RTF:       {latency_ms / duration_ms:.2f}x")

    return b"".join(chunks)


async def main():
    print("=" * 60)
    print("TTS TEST: Dual Backend (FasterQwen3TTS / Qwen3TTS)")
    print("=" * 60)

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    print(f"  Output:  {OUTPUT_DIR}")

    config = TTSConfig()
    tts = TextToSpeech(config)

    print(f"  Backend: {tts._backend}")
    print(f"  Speaker: {tts._speaker}")
    print(f"  Model:   {config.model_id}")
    print(f"  Rate:    {SAMPLE_RATE}Hz")

    # Test blocking synthesis
    for idx, prompt in enumerate(TEST_PROMPTS):
        result = test_synthesize(tts, prompt)
        filename = f"test_{idx:02d}_sync.wav"
        filepath = os.path.join(OUTPUT_DIR, filename)
        save_wav(result.audio, filepath)
        print(f"  Saved:    {filename}")

    # Test streaming synthesis
    for idx, prompt in enumerate(TEST_PROMPTS):
        raw = await test_synthesize_stream(tts, prompt)
        audio_np = np.frombuffer(raw, dtype=np.float32)
        filename = f"test_{idx:02d}_stream.wav"
        filepath = os.path.join(OUTPUT_DIR, filename)
        save_wav(audio_np, filepath)
        print(f"  Saved:    {filename}")

    # Cleanup
    await tts.close()

    print(f"\n{'=' * 60}")
    print("DONE")
    print(f"{'=' * 60}")


if __name__ == "__main__":
    asyncio.run(main())
