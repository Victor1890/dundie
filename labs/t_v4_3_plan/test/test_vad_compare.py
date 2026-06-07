"""BENCHMARKING ONLY - Not part of the test suite.

Compares RMS vs Silero VAD for performance analysis.
Run manually: python test/test_vad_compare.py

Runs three implementations on identical 24kHz audio chunks:
1. RMS-based VAD
2. Silero VAD (fixed custom state machine)
3. Silero VAD (official VADIterator)

Measures: detection events, processing speed, memory, speech probabilities.
"""

import os
import sys
import time
import tracemalloc

import numpy as np
import soundfile as sf
import torch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

AUDIO_FILE = os.path.join(
    os.path.dirname(__file__), "..", "..", "recordings", "voice_avatar_session_id.wav"
)

CHUNK_SIZE = 768  # samples per chunk at 24kHz (32ms)


def load_audio(path: str) -> tuple[torch.Tensor, int]:
    audio, sr = sf.read(path, dtype="float32")
    if audio.ndim > 1:
        audio = audio.mean(axis=1)
    return torch.from_numpy(audio), sr


# -- RMS VAD ----------------------------------------------------------------
def run_rms_vad(audio: torch.Tensor) -> dict:
    from config import VADConfig
    from engine.vad import SpeechState
    from engine.vad import VADEngine as RMSVADEngine

    config = VADConfig()
    vad = RMSVADEngine(config)

    events = []
    phrases = []
    chunk_latencies = []
    probs = []

    tracemalloc.start()
    mem_before = tracemalloc.get_traced_memory()[0]

    t0 = time.perf_counter()
    for i in range(0, len(audio), CHUNK_SIZE):
        chunk = audio[i : i + CHUNK_SIZE]
        if len(chunk) < CHUNK_SIZE:
            chunk = torch.nn.functional.pad(chunk, (0, CHUNK_SIZE - len(chunk)))

        ct0 = time.perf_counter()
        result = vad.process(chunk)
        ct1 = time.perf_counter()
        chunk_latencies.append((ct1 - ct0) * 1000)

        ts = i / 24000  # 24kHz input
        probs.append(result.confidence)

        if result.state == SpeechState.JUST_STARTED:
            events.append(("START", ts, result.confidence))
        elif result.state == SpeechState.JUST_ENDED:
            events.append(("END", ts, result.confidence))
            if result.audio_chunk is not None:
                phrases.append(result.audio_chunk)

    total_time = (time.perf_counter() - t0) * 1000
    mem_after = tracemalloc.get_traced_memory()[0]
    tracemalloc.stop()

    return {
        "name": "RMS",
        "events": events,
        "phrases": phrases,
        "total_time_ms": total_time,
        "chunk_latencies": chunk_latencies,
        "mem_bytes": mem_after - mem_before,
        "probs": np.array(probs),
    }


# -- Silero VAD (fixed) ----------------------------------------------------
def run_silero_vad(audio: torch.Tensor) -> dict:
    from engine.sileto_vad import SpeechState, VADConfig
    from engine.sileto_vad import VADEngine as SileroVADEngine

    config = VADConfig()
    vad = SileroVADEngine(config)

    events = []
    phrases = []
    chunk_latencies = []
    probs = []

    tracemalloc.start()
    mem_before = tracemalloc.get_traced_memory()[0]

    t0 = time.perf_counter()
    for i in range(0, len(audio), CHUNK_SIZE):
        chunk = audio[i : i + CHUNK_SIZE]
        if len(chunk) < CHUNK_SIZE:
            chunk = torch.nn.functional.pad(chunk, (0, CHUNK_SIZE - len(chunk)))

        ct0 = time.perf_counter()
        result = vad.process(chunk)
        ct1 = time.perf_counter()
        chunk_latencies.append((ct1 - ct0) * 1000)

        ts = i / 24000
        probs.append(result.confidence)

        if result.state == SpeechState.JUST_STARTED:
            events.append(("START", ts, result.confidence))
        elif result.state == SpeechState.JUST_ENDED:
            events.append(("END", ts, result.confidence))
            if result.audio_chunk is not None:
                phrases.append(result.audio_chunk)

    total_time = (time.perf_counter() - t0) * 1000
    mem_after = tracemalloc.get_traced_memory()[0]
    tracemalloc.stop()

    return {
        "name": "Silero (fixed)",
        "events": events,
        "phrases": phrases,
        "total_time_ms": total_time,
        "chunk_latencies": chunk_latencies,
        "mem_bytes": mem_after - mem_before,
        "probs": np.array(probs),
    }


# -- Silero VAD (official VADIterator) --------------------------------------
def run_silero_iterator(audio: torch.Tensor) -> dict:
    import torchaudio

    torch.set_num_threads(1)

    model, utils = torch.hub.load(
        repo_or_dir="snakers4/silero-vad",
        model="silero_vad",
        force_reload=False,
        onnx=False,
    )
    model.eval()

    VADIterator = utils[3]
    vad_iter = VADIterator(model, sampling_rate=16000)

    events = []
    phrases = []
    chunk_latencies = []
    probs = []

    tracemalloc.start()
    mem_before = tracemalloc.get_traced_memory()[0]

    # Accumulate audio during speech for phrase assembly
    buffer = []
    speech_start_sample = 0

    t0 = time.perf_counter()
    for i in range(0, len(audio), CHUNK_SIZE):
        chunk_24k = audio[i : i + CHUNK_SIZE]
        if len(chunk_24k) < CHUNK_SIZE:
            chunk_24k = torch.nn.functional.pad(
                chunk_24k, (0, CHUNK_SIZE - len(chunk_24k))
            )

        # Resample to 16kHz for Silero
        chunk_16k = torchaudio.functional.resample(chunk_24k, 24000, 16000)

        if len(chunk_16k) < 512:
            continue

        vad_input = chunk_16k[:512]

        ct0 = time.perf_counter()
        with torch.no_grad():
            speech_prob = model(vad_input, 16000).item()
        ct1 = time.perf_counter()
        chunk_latencies.append((ct1 - ct0) * 1000)

        ts = i / 24000
        probs.append(speech_prob)

        # Use VADIterator for state management
        speech_dict = vad_iter(vad_input, return_seconds=False)

        if speech_dict is not None:
            if "start" in speech_dict:
                events.append(("START", ts, speech_prob))
                buffer = [chunk_24k]
                speech_start_sample = i
            elif "end" in speech_dict:
                events.append(("END", ts, speech_prob))
                buffer.append(chunk_24k)
                # Assemble phrase from buffered chunks
                if buffer:
                    phrase = torch.cat(buffer)
                    phrases.append(phrase)
                buffer = []
        elif buffer:
            buffer.append(chunk_24k)

    total_time = (time.perf_counter() - t0) * 1000
    mem_after = tracemalloc.get_traced_memory()[0]
    tracemalloc.stop()

    model.reset_states()

    return {
        "name": "Silero (VADIterator)",
        "events": events,
        "phrases": phrases,
        "total_time_ms": total_time,
        "chunk_latencies": chunk_latencies,
        "mem_bytes": mem_after - mem_before,
        "probs": np.array(probs),
    }


# -- Compare ----------------------------------------------------------------
def print_stats(name: str, result: dict):
    probs = result["probs"]
    starts = sum(1 for e in result["events"] if e[0] == "START")
    ends = sum(1 for e in result["events"] if e[0] == "END")
    print(f"\n  {name}")
    print(f"  {'':>30} {'Phrases':>8} {'START':>6} {'END':>5} {'Time':>8} {'Mem':>8}")
    print(
        f"  {'':>30} {len(result['phrases']):>8} {starts:>6} {ends:>5} {result['total_time_ms']:>7.1f}ms {result['mem_bytes'] / 1024:>6.1f}KB"
    )

    lats = result["chunk_latencies"]
    print(
        f"  {'Chunk latency (ms)':<30} avg={np.mean(lats):.2f} p50={np.median(lats):.2f} p95={np.percentile(lats, 95):.2f} max={max(lats):.2f}"
    )

    print(
        f"  {'Speech probability':<30} min={probs.min():.4f} max={probs.max():.4f} mean={probs.mean():.4f} std={probs.std():.4f}"
    )
    above = {t: np.sum(probs > t) for t in [0.1, 0.2, 0.3, 0.4, 0.5]}
    print(
        f"  {'Chunks above threshold':<30} >0.1={above[0.1]} >0.3={above[0.3]} >0.5={above[0.5]}"
    )


def compare(rms: dict, silero: dict, iterator: dict):
    print("\n" + "=" * 70)
    print("VAD COMPARISON: RMS vs Silero (fixed) vs Silero (VADIterator)")
    print("=" * 70)

    print_stats("RMS VAD", rms)
    print_stats("Silero (fixed)", silero)
    print_stats("Silero (VADIterator)", iterator)

    # Event timestamps
    print(f"\n{'-' * 70}")
    print("EVENT TIMESTAMPS")
    print(f"{'-' * 70}")
    print(f"\n{'#':<4} {'RMS':<25} {'Silero (fixed)':<25} {'VADIterator':<25}")
    print(f"{'-' * 4} {'-' * 23} {'-' * 23} {'-' * 23}")

    max_events = max(len(rms["events"]), len(silero["events"]), len(iterator["events"]))
    for i in range(max_events):

        def fmt(evts, idx):
            if idx < len(evts):
                return f"{evts[idx][0]} {evts[idx][1]:.2f}s"
            return ""

        r = fmt(rms["events"], i)
        s = fmt(silero["events"], i)
        v = fmt(iterator["events"], i)
        print(f"{i + 1:<4} {r:<25} {s:<25} {v:<25}")

    # Verdict
    speed_rms = rms["total_time_ms"]
    speed_sil = silero["total_time_ms"]
    speed_itr = iterator["total_time_ms"]

    print(f"\n{'=' * 70}")
    print("VERDICT")
    print(f"{'=' * 70}")
    print(f"  Detection:")
    print(
        f"    RMS:              {len(rms['phrases'])} phrases, {sum(1 for e in rms['events'] if e[0] == 'START')} START, {sum(1 for e in rms['events'] if e[0] == 'END')} END"
    )
    print(
        f"    Silero (fixed):   {len(silero['phrases'])} phrases, {sum(1 for e in silero['events'] if e[0] == 'START')} START, {sum(1 for e in silero['events'] if e[0] == 'END')} END"
    )
    print(
        f"    VADIterator:      {len(iterator['phrases'])} phrases, {sum(1 for e in iterator['events'] if e[0] == 'START')} START, {sum(1 for e in iterator['events'] if e[0] == 'END')} END"
    )
    print(f"  Speed:")
    print(f"    RMS:              {speed_rms:.1f}ms (baseline)")
    print(f"    Silero (fixed):   {speed_sil:.1f}ms ({speed_sil / speed_rms:.1f}x)")
    print(f"    VADIterator:      {speed_itr:.1f}ms ({speed_itr / speed_rms:.1f}x)")
    print(f"  Memory:")
    print(f"    RMS:              {rms['mem_bytes'] / 1024:.1f} KB")
    print(f"    Silero (fixed):   {silero['mem_bytes'] / 1024:.1f} KB")
    print(f"    VADIterator:      {iterator['mem_bytes'] / 1024:.1f} KB")
    print(f"  Dependencies:")
    print(f"    RMS:              numpy only")
    print(f"    Silero (fixed):   torch + silero model + torchaudio")
    print(f"    VADIterator:      torch + silero model + torchaudio")


# -- Main -------------------------------------------------------------------
if __name__ == "__main__":
    print(f"Loading audio: {AUDIO_FILE}")
    audio, sr = load_audio(AUDIO_FILE)
    print(
        f"  Sample rate: {sr} Hz | Duration: {len(audio) / sr:.2f}s | Samples: {len(audio)}"
    )
    print(
        f"  Chunk size: {CHUNK_SIZE} samples ({CHUNK_SIZE / sr * 1000:.1f}ms at {sr}Hz)"
    )
    print(f"  Feeding as 24kHz (matching browser AudioWorklet output)")

    print("\nRunning RMS VAD...")
    rms_result = run_rms_vad(audio)

    print("Running Silero VAD (fixed)...")
    silero_result = run_silero_vad(audio)

    print("Running Silero VAD (VADIterator)...")
    iterator_result = run_silero_iterator(audio)

    compare(rms_result, silero_result, iterator_result)
