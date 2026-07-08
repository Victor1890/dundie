<div align="center">
  <h1>Voice Assistant</h1>
  <p><em>🎙️ Real-time voice assistant: speak naturally, get instant text responses. VAD → STT → LLM pipeline over WebSocket.</em></p>
</div>

## What is it?

A real-time voice assistant pipeline that runs in your browser. You speak, it listens, transcribes, and responds — all under 800ms.

```
Browser mic → WebSocket → VAD → STT → LLM → JSON response
```

No TTS. No heavy frameworks. Just clean Python: FastAPI, Faster-Whisper, Silero VAD, and any OpenAI-compatible LLM.

## Features

- **Real-time VAD**: Two engines — Silero (neural, accurate) or RMS (lightweight, fast)
- **Instant STT**: Faster-Whisper with GPU acceleration, <400ms transcription
- **Flexible LLM**: Works with LM Studio, Ollama, OpenAI, or any compatible API
- **Barge-in**: Interrupt the assistant mid-response by speaking
- **Echo cancellation**: Prevents the assistant from hearing itself
- **Conversation memory**: Maintains turn history for contextual responses
- **Frozen config**: Immutable dataclasses, no runtime surprises
- **Thread-safe**: VAD engines use `RLock` for concurrent access

## Quick Start

```bash
# Install dependencies
pip install fastapi uvicorn torch torchaudio numpy faster-whisper httpx

# Start the server
python main.py

# Open your browser console and connect
const ws = new WebSocket("ws://localhost:4000/ws/transcriptions/demo");
ws.onmessage = (e) => console.log(JSON.parse(e.data));
```

> The server starts on `http://localhost:4000`. Send float32 audio at 24kHz over WebSocket, receive JSON responses.

## Platform Support

| Platform | STT | LLM | TTS | Status |
|---|---|---|---|---|
| **CUDA (NVIDIA)** | Faster-Whisper | OpenAI-compatible | faster-qwen3-tts | Verified |
| **Apple Silicon (MPS)** | Experimental | OpenAI-compatible | faster-qwen3-tts (fork pin) | Experimental |
| **CPU only** | Slow (not recommended) | OpenAI-compatible | Not supported | Untested |

> TTS requires CUDA or Apple Silicon (MPS via fork pin). CPU-only: pipeline runs VAD → STT → LLM without TTS.

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    Browser (client/)                    │
│              Captures mic → 24kHz float32                │
└───────────────────────┬─────────────────────────────────┘
                        │ binary WebSocket frames
                        ▼
┌─────────────────────────────────────────────────────────┐
│              FastAPI Server (main.py)                   │
│           /ws/transcriptions/{session_id}               │
└───────────────────────┬─────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────┐
│              SessionHandler (session.py)                │
│           One instance per WebSocket connection         │
│                                                         │
│  ┌──────────┐   ┌──────────┐   ┌─────────────────┐      │
│  │   VAD    │──▶│   STT    │──▶│       LLM       │      │
│  │ Engine   │   │ Engine   │   │      Engine     │      │
│  └──────────┘   └──────────┘   └─────────────────┘      │
│       ▲                                   ▲             │
│       └────── ConversationManager ────────┘             │
└─────────────────────────────────────────────────────────┘
                        │
                        ▼ JSON
              Browser receives response
```

## How It Works

A real session looks like this:

```bash
$ python main.py

INFO:     Starting voice assistant on device: cuda
INFO:     Config: host=0.0.0.0, port=4000
INFO:     Uvicorn running on http://0.0.0.0:4000
```

**Client sends audio chunks → Server processes the pipeline:**

```
[0.00s] SPEECH START (Silero prob: 0.82)
[0.00s] Listening the voice user
[2.31s] SPEECH END   (Silero prob: 0.12)
  → STT processing (76,800 samples)...
  → Transcript: "What's the weather like today?" (187ms)
  → LLM generating...
  → Response: "It's sunny and 72°F right now. Perfect day to go outside!" (312ms)
```

**Barge-in in action:**

```
[5.00s] SPEECH START (user interrupts assistant)
[5.00s] Interrupt event set
[5.00s] Assistant stopped speaking (interrupted)
[7.20s] SPEECH END
  → Transcript: "Actually, what about tomorrow?" (195ms)
  → Response: "Tomorrow looks rainy with a high of 58°F." (289ms)
```

## VAD Engine Comparison

| | Silero (default) | RMS |
|---|---|---|
| **Method** | Neural network | Signal energy |
| **Accuracy** | Higher | Lower |
| **Speed** | ~2-3ms/chunk | ~0.5ms/chunk |
| **Dependencies** | torch + silero model | numpy only |
| **Best for** | Production | Low-resource / testing |

```bash
# Benchmark both on your audio
python test/test_vad_compare.py

# Output:
# ═══════════════════════════════════════════════════════
# VAD COMPARISON: RMS vs Silero
# ═══════════════════════════════════════════════════════
#   RMS VAD
#     Phrases: 5  START: 5  END: 5  Time: 342.1ms  Mem: 12.3KB
#   Silero (fixed)
#     Phrases: 5  START: 5  END: 5  Time: 891.4ms  Mem: 45.6KB
```

## Configuration

All settings are **frozen dataclasses** — change them in code, never at runtime.

| Setting | Default | Description |
|---|---|---|
| `vad_type` | `"silero"` | VAD engine: `"silero"` or `"rms"` |
| `stt.model_size` | `"large-v3-turbo"` | Whisper model variant |
| `stt.device` | `"cuda"` | `"cuda"` or `"cpu"` |
| `llm.model_id` | `"google/gemma-4-e2b"` | Model to use |
| `llm.base_url` | `"http://localhost:1234"` | LLM API endpoint |
| `llm.temperature` | `0.8` | Sampling temperature |
| `audio.sample_rate` | `24000` | Browser capture rate |
| `port` | `4000` | Server port |

<details>
<summary>Full configuration reference</summary>

```python
@dataclass(frozen=True)
class AppConfig:
    vad_type: Literal["rms", "silero"] = "silero"
    audio: AudioConfig          # sample_rate=24000, channels=1, dtype="float32"
    stt: STTConfig              # model_size="large-v3-turbo", device="cuda", beam_size=1
    vad: SileroVADConfig        # threshold=0.65, min_speech_ms=100, min_silence_ms=400
    llm: LLMConfig              # provider="openai", timeout_s=3600.0
    latency: LatencyConfig      # vad_ms=50, stt_ms=400, llm_ms=300, total_ms=800
    host: str = "0.0.0.0"
    port: int = 4000
```

</details>

## Project Structure

```
t_v4_3_plan/
├── config.py                # Frozen configuration dataclasses
├── main.py                  # FastAPI server + WebSocket endpoint
├── session.py               # SessionHandler (core coordinator)
├── engine/
│   ├── __init__.py
│   ├── vad.py               # RMS-based VAD
│   ├── silero_vad.py        # Silero neural VAD
│   ├── stt.py               # Faster-Whisper STT
│   ├── llm.py               # OpenAI-compatible LLM client
│   └── conversation.py      # Conversation state + history
├── client/                  # Browser client (empty — implement yours)
└── test/
    ├── test_vad.py          # VAD with real audio
    ├── test_stt.py          # STT with real audio
    ├── test_llm.py          # LLM generation
    ├── test_pipeline.py     # End-to-end pipeline
    └── test_vad_compare.py  # RMS vs Silero benchmark
```

## Running Tests

```bash
# VAD with real audio
python test/test_vad.py

# STT transcription
python test/test_stt.py

# LLM generation (requires running LLM server)
python test/test_llm.py

# Full pipeline: VAD → STT → LLM
python test/test_pipeline.py

# Benchmark RMS vs Silero
python test/test_vad_compare.py
```

<details>
<summary>Expected test output</summary>

```bash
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
  -> Response: "I'm doing great, thanks for asking! How can I help you today?" (341ms)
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

</details>

## WebSocket Protocol

| Direction | Type | Format |
|---|---|---|
| Client → Server | Audio | Binary: `float32` PCM, 24kHz, mono |
| Server → Client | Transcription | `{"type": "transcription", "text": "..."}` |
| Server → Client | Response | `{"type": "response", "text": "...", "latency_ms": 150}` |
| Server → Client | Error | `{"type": "error", "message": "..."}` |

## Endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | Health check: `{"status": "ok", "device": "cuda"}` |
| `GET` | `/stats` | Server config summary |
| `WS` | `/ws/transcriptions/{session_id}` | Voice assistant WebSocket |

## Dependencies

```
fastapi>=0.104.0
uvicorn>=0.24.0
torch>=2.1.0
torchaudio>=2.1.0
numpy>=1.24.0
faster-whisper>=0.10.0
httpx>=0.25.0
```

## Tips

- **GPU matters**: STT on CUDA is ~10x faster than CPU. Use `device="cuda"`.
- **Echo cancellation**: The assistant ignores audio for 500ms after responding. Adjust `echo_cooldown_ms` if you experience feedback.
- **Barge-in**: Just start speaking while the assistant is responding — it will stop.
- **LLM timeout**: Default is 3600s (1 hour). For local models, set `timeout_s=30` to catch slowdowns.
- **Audio format**: Browser must send `float32` PCM at 24kHz mono. Use `AudioWorklet` for best results.
- **Empty transcriptions**: The pipeline skips LLM calls for empty or too-quiet audio (< 0.01 amplitude).
