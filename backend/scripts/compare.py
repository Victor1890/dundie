"""PROTOTYPE, throwaway. Whisper models and hints on the recorded clips (#184).

uv run python scripts/compare.py <model name or folder> <clip prefix> [plain] [hint]
"""

import re
import sys
import time
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import phrase_rule as p  # noqa: E402
from call import transcript  # noqa: E402
from faster_whisper import WhisperModel  # noqa: E402

HINT = "Eimy, search for the weather in Madrid. Search for the price of a laptop."
ECHO = re.compile(  # from the first copy of the hint to the end: the repeats can be cut off
    r"(?:eimy,? )?search for (?:the weather in madrid|the price of a laptop)\b.*", re.I | re.S
)


model = WhisperModel(sys.argv[1], device="cpu", compute_type="int8", cpu_threads=4)
transcript.QUIET_SAMPLES = int(1.5 * p.SAMPLE_RATE)


def hear(audio: np.ndarray, hint: str | None) -> str:
    n = int(len(audio) * 16000 / p.SAMPLE_RATE)
    x = np.interp(np.linspace(0, len(audio) - 1, n), np.arange(len(audio)), audio)
    segments, _ = model.transcribe(
        x.astype("float32"), language="en", beam_size=1, temperature=0.0, initial_prompt=hint
    )
    text = " ".join(s.text.strip() for s in segments).strip()
    return ECHO.sub("", text).strip() if hint else text  # Whisper may repeat the hint


hear(np.zeros(p.SAMPLE_RATE, "<f4"), None)
for mode in sys.argv[3:] or ["plain", "hint"]:
    print(f"---- {mode}", flush=True)
    times, hits, files = [], 0, sorted(p.HERE.glob(sys.argv[2] + "*.wav"))
    for f in files:
        with wave.open(str(f)) as w:
            x = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype("<f4") / 32767
        found: list[np.ndarray] = []
        detector = transcript.UtteranceDetector(found.append)
        for c in p.chunks(np.concatenate([x, np.zeros(2 * p.SAMPLE_RATE, "<f4")])):
            detector.feed(c.tobytes())
        out = []
        for audio in found:
            t = time.perf_counter()
            out.append(hear(audio, HINT if mode == "hint" else None))
            times.append(time.perf_counter() - t)
        hit = any(p.fixed(o) is not None for o in out)
        hits += hit
        print(f"{f.stem} {'HIT ' if hit else 'miss'} {' | '.join(out)}", flush=True)
    print(
        f"phrase in {hits} of {len(files)}, whisper {np.median(times):.1f} s, max {max(times):.1f}"
    )
