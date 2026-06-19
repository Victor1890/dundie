# Test Suite

**Directory:** `test/`

## Quick Run

```bash
# All tests
python test/test_vad.py
python test/test_stt.py
python test/test_llm.py
python test/test_pipeline.py
python test/test_vad_compare.py
```

## Test Reference

### test_vad.py — VAD with Real Audio

Tests both RMS and Silero VAD engines on a real WAV file.

```
$ python test/test_vad.py

Loaded: recordings/voice_avatar_session_id.wav
  Sample rate: 16000 Hz | Duration: 12.50s
  Resampled to 24000 Hz

--- RMS VAD ---
[ 0.32s] SPEECH START (RMS: 1247)
[ 2.31s] SPEECH END   (RMS: 623)
[ 4.10s] SPEECH START (RMS: 1089)
[ 5.87s] SPEECH END   (RMS: 534)

--- Silero VAD ---
[ 0.29s] SPEECH START (prob: 0.82)
[ 2.28s] SPEECH END   (prob: 0.12)
[ 4.05s] SPEECH START (prob: 0.78)
[ 5.84s] SPEECH END   (prob: 0.09)
```

**What it tests:**
- VAD detects speech start/end correctly
- Audio chunks are returned on JUST_ENDED
- Both engines produce consistent results

---

### test_stt.py — STT Transcription

Tests Faster-Whisper with a real audio file.

```
$ python test/test_stt.py

Loaded: recordings/voice_avatar_session_id.wav
  Sample rate: 16000 Hz
  Duration: 12.50s

Resampled to 24kHz: 300000 samples (12.50s)

Transcription result:
  Text:       "Hello, how are you doing today?"
  Language:   en
  Confidence: 0.9842
  Device:     cuda
  STT time:   187ms
  Audio dur:  2000ms
  RTF:        0.09x
```

**What it tests:**
- Model loads and transcribes correctly
- Resampling works (16kHz → 24kHz)
- RTF (real-time factor) is reasonable

---

### test_llm.py — LLM Generation

Tests OpenAI-compatible API with streaming and non-streaming.

```
$ python test/test_llm.py

--- generate() ---
  Text:     "The weather today is sunny with a high of 75°F."
  Latency:  312ms
  Tokens:   12
  Model:    google/gemma-4-e2b

--- generate_stream() ---
  Full:  "Once upon a time, there was a curious cat."
```

**Environment variables:**

| Variable | Default | Description |
|---|---|---|
| `OPENAI_API_KEY` | `lm-studio-api-key` | API key |
| `LLM_BASE_URL` | `http://localhost:1234` | API endpoint |
| `LLM_MODEL_ID` | `google/gemma-4-e2b` | Model to use |

**What it tests:**
- Non-streaming generation returns complete response
- Streaming yields text chunks
- Latency is tracked

---

### test_pipeline.py — End-to-End

Full pipeline: VAD → STT → LLM on real audio.

```
$ python test/test_pipeline.py

Device: cuda
LLM:   google/gemma-4-e2b @ http://localhost:1234

Loaded: recordings/voice_avatar_session_id.wav
  Sample rate: 16000 Hz | Duration: 12.50s
  Resampled to 24000 Hz (300000 samples)

Pipeline: 938 chunks @ 32ms each

============================================================
[ 0.32s] SPEECH START (RMS: 1247)
  -> STT processing (38400 samples)...
  -> Transcript: "Hello, how are you?" (195ms)
  -> LLM generating...
  -> Response: "I'm doing great! How can I help?" (341ms)
------------------------------------------------------------
[ 3.84s] SPEECH END   (RMS: 623)
  -> Transcript: "What time is it?" (167ms)
  -> Response: "It's currently 3:42 PM." (198ms)
------------------------------------------------------------

============================================================
Summary:
  Turns:      2
  Total time: 8432ms
  STT total:  362ms
  LLM total:  539ms
  Pipeline:   67% of real-time
============================================================
```

**What it tests:**
- Full pipeline works end-to-end
- Timing for each stage
- Real-time factor calculation
- EOF flush (speech at end of file)

---

### test_vad_compare.py — RMS vs Silero Benchmark

Performance comparison between VAD engines.

```
$ python test/test_vad_compare.py

══════════════════════════════════════════════════════════════════════
VAD COMPARISON: RMS vs Silero (fixed)
══════════════════════════════════════════════════════════════════════

  RMS VAD
                               Phrases    START     END     Time      Mem
                                    5        5       5   342.1ms   12.3KB

  Chunk latency (ms)         avg=0.34 p50=0.31 p95=0.52 max=1.87

  Silero (fixed)
                               Phrases    START     END     Time      Mem
                                    5        5       5   891.4ms   45.6KB

  Chunk latency (ms)         avg=0.95 p50=0.89 p95=1.23 max=3.41

EVENT TIMESTAMPS
--------------------------------------------------------------
#    RMS                     Silero (fixed)
--------------------------------------------------------------
1    START 0.32s             START 0.29s
2    END 2.31s               END 2.28s
3    START 4.10s             START 4.05s
4    END 5.87s               END 5.84s

══════════════════════════════════════════════════════════════════════
VERDICT
══════════════════════════════════════════════════════════════════════
  Speed:
    RMS:              342.1ms (baseline)
    Silero (fixed):   891.4ms (2.6x)
  Memory:
    RMS:              12.3 KB
    Silero (fixed):   45.6 KB
  Dependencies:
    RMS:              numpy only
    Silero (fixed):   torch + silero model + torchaudio
```

**What it measures:**
- Detection events (START/END count)
- Processing speed (total time)
- Memory usage
- Chunk-level latency percentiles (p50, p95, max)
- Speech probability distribution

## Test Audio

Tests expect a WAV file at:

```
../../recordings/voice_avatar_session_id.wav
```

Relative to the `test/` directory.
