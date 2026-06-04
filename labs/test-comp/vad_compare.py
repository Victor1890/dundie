"""
Diagnostic script: compare VADProcessor behavior with two configs.

Config A (current t_v4_1):  vad_mode=2, min_silence=5
Config B (notebook match):  vad_mode=3, min_silence=10

Reads recordings/voice_avatar_session_id.wav and runs both configs,
printing phrase count, timestamps, and silence counter per frame.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "t_v4_1"))

import wave
import numpy as np
from vad_processor import VADProcessor
from models import VADState

AUDIO_FILE = Path(__file__).resolve().parent.parent / "recordings" / "voice_avatar_session_id+1.wav"
FRAME_MS = 30
SAMPLE_RATE = 16000
MAX_PHRASE_CHUNKS = 10000
PRE_ROLL_CHUNKS = 3


def run_vad(label: str, vad_mode: int, min_silence_chunks: int, audio_data: np.ndarray):
    print(f"\n{'='*60}")
    print(f"  {label}")
    print(f"  vad_mode={vad_mode}  min_silence={min_silence_chunks}")
    print(f"{'='*60}")

    processor = VADProcessor(
        sample_rate=SAMPLE_RATE,
        vad_mode=vad_mode,
        frame_ms=FRAME_MS,
        max_phrase_chunks=MAX_PHRASE_CHUNKS,
        min_silence_chunks=min_silence_chunks,
        pre_roll_chunks=PRE_ROLL_CHUNKS,
    )

    state = processor.create_state()
    samples_per_frame = SAMPLE_RATE * FRAME_MS // 1000
    phrase_count = 0
    phrases = []

    for start in range(0, len(audio_data), samples_per_frame):
        frame = audio_data[start : start + samples_per_frame]

        if len(frame) < samples_per_frame:
            break

        frame_bytes = frame.tobytes()
        timestamp = start / SAMPLE_RATE

        state, completed_phrase = processor.process_chunk(frame_bytes, state)

        if completed_phrase:
            phrase_count += 1
            duration = len(completed_phrase) / (SAMPLE_RATE * 2)
            print(f"  --> PHRASE #{phrase_count} at {timestamp:.2f}s  duration={duration:.3f}s")
            phrases.append((timestamp, duration))

        sys.stdout.write(
            f"\r  [{timestamp:6.2f}s] "
            f"STATE={state.state:<10} "
            f"SILENCE={state.silence_counter:<3} "
            f"PHRASES={phrase_count}"
        )
        sys.stdout.flush()

    print(f"\n\n  RESULT: {phrase_count} phrases detected")
    for i, (ts, dur) in enumerate(phrases):
        print(f"    phrase_{i}: start={ts:.2f}s  duration={dur:.3f}s")

    return phrase_count


def main():
    if not AUDIO_FILE.exists():
        print(f"ERROR: {AUDIO_FILE} not found")
        sys.exit(1)

    print(f"Reading: {AUDIO_FILE}")

    with wave.open(str(AUDIO_FILE), "rb") as wf:
        sample_rate = wf.getframerate()
        raw_audio = wf.readframes(wf.getnframes())

    print(f"Sample rate: {sample_rate} Hz")
    print(f"Duration: {len(raw_audio) / (sample_rate * 2):.2f}s")

    audio_data = np.frombuffer(raw_audio, dtype=np.int16)

    count_a = run_vad(
        label="Config A: vad_mode=2, min_silence=5 (CURRENT t_v4_1)",
        vad_mode=2,
        min_silence_chunks=5,
        audio_data=audio_data,
    )

    count_b = run_vad(
        label="Config B: vad_mode=3, min_silence=10 (NOTEBOOK)",
        vad_mode=3,
        min_silence_chunks=10,
        audio_data=audio_data,
    )

    print(f"\n{'='*60}")
    print(f"  SUMMARY")
    print(f"{'='*60}")
    print(f"  Config A (current):  {count_a} phrases")
    print(f"  Config B (notebook): {count_b} phrases")
    print(f"  Notebook reference:  9 phrases")
    print(f"{'='*60}")

    if count_b == 9:
        print("  Config B matches notebook. Use these params in config.py.")
    else:
        print(f"  WARNING: Config B produced {count_b} phrases, expected 9.")


if __name__ == "__main__":
    main()
