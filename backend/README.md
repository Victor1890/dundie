# Dundie Backend

Real-time voice assistant backend. You speak, it listens, transcribes, replies — and speaks back over WebSocket. Full pipeline: **Silero VAD → Faster-Whisper STT → Hallucination Filter → OpenAI-compatible LLM → faster-qwen3-tts**, all streaming, sub-1s latency target.

Peer, not hub-and-spoke: every WebSocket connection gets its own `Pipeline` with isolated VAD state, echo buffers, and conversation history. The backend ships as a self-hosted FastAPI app — clone the repo, run the server, point a browser at it.

```
Browser mic ──float32 PCM @24kHz──▶  WebSocket  ──▶  VAD ──▶ STT ──▶ Filter ──▶ LLM ──▶ TTS ──▶ Browser
   ▲                                                                                          │
   └────────────────────────── binary audio chunks + JSON messages ◀──────────────────────────┘
```

## Features

- **Single backend per stage.** Silero neural VAD, Faster-Whisper STT, `faster-qwen3-tts` TTS — no toggles, no fallback paths. Engine Protocols (`engine/protocols.py`) are the seam where a future backend would slot in.
- **Streaming everywhere.** Partial transcriptions during speech, chunked LLM tokens, chunked TTS audio. Nothing waits for the whole response before sending the first byte.
- **Barge-in.** Start speaking while the assistant is mid-response — LLM/TTS streaming aborts, the pipeline resets, `interrupted` is sent.
- **Echo cancellation.** RMS-correlation against a TTS reference buffer stops the assistant from hearing itself.
- **Hallucination filter.** Low-confidence, repeated, and known-artifact STT output (`"thank you for watching"`, etc.) is dropped before it ever reaches the LLM.
- **Conversation memory.** Last N turns feed the LLM's context window.
- **Per-connection isolation.** One `SessionHandler` + one `Pipeline` per WebSocket — no shared mutable state across users. Reconnection via a 30s grace pool keyed by `session_id`.
- **Graceful shutdown.** Server lifespan drains and interrupts all active sessions, then closes their sockets.
- **Frozen config.** Every setting is a `@dataclass(frozen=True)` — change it in source, never at runtime.
- **Backpressure signaling.** When the server drops audio chunks, it sends the client an explicit `overloaded` message.
- **Typed protocol.** Every server→client message is a Pydantic model. Every failure path carries a structured `ErrorCode`, never an ad hoc string.

## Quick Start

### Prerequisites

- **Python 3.10+**
- **[uv](https://docs.astral.sh/uv/)** — the install scripts use it
- **A GPU is strongly recommended.** STT on CPU is ~10x slower; TTS only works on CUDA or Apple Silicon (MPS).
- **An OpenAI-compatible LLM endpoint** reachable from the server. Default config expects one at `http://localhost:1234` (e.g. [LM Studio](https://lmstudio.ai/) or [Ollama](https://ollama.com/)).
- **Optional:** `HF_TOKEN` env var — some gated HuggingFace models (e.g. Qwen3-TTS) need it to download.

### Install & run

```bash
# from the backend/ directory
./setup.sh                    # macOS / Linux — or setup_windows.bat on Windows
source .venv/bin/activate

python -m src                 # starts uvicorn on http://0.0.0.0:4000
```

`setup.sh` / `setup_windows.bat` will: create a `.venv`, install torch (CUDA 12.8 wheel if `nvidia-smi` finds a GPU, else CPU), install the rest of the deps, verify CUDA, and pre-download the VAD/STT/TTS models from HuggingFace.

### Connect a client

The browser sends **binary** WebSocket frames: float32 PCM, 24kHz, mono. The server replies with **JSON** messages (see [WebSocket Protocol](#websocket-protocol)).

```js
const ws = new WebSocket("ws://localhost:4000/ws/transcriptions/demo");

ws.onmessage = (e) => {
  // JSON control messages (text frames)
  if (typeof e.data === "string") console.log(JSON.parse(e.data));
  // TTS audio (binary frames, float32 PCM @24kHz)
  if (e.data instanceof Blob) console.log("audio chunk", e.data.size);
};

// send 24kHz float32 mic audio as binary frames
// (use an AudioWorklet — see pipeline note below)
```

> Server starts on `http://localhost:4000`. Send float32 audio at 24kHz over WebSocket, receive JSON control messages and binary audio chunks back.

## Platform Support

| Platform                 | VAD       | STT                     | TTS                                  | Status        |
| ------------------------ | --------- | ----------------------- | ------------------------------------ | ------------- |
| **NVIDIA (CUDA)**        | Silero ✓  | Faster-Whisper (fast)   | faster-qwen3-tts (CUDA graph stream) | Verified      |
| **Apple Silicon (MPS)**  | Silero ✓  | Experimental            | faster-qwen3-tts (MPS, via fork pin) | Experimental  |
| **CPU only**             | Silero ✓  | Slow (not recommended)   | Not supported                        | Untested      |

> Apple Silicon MPS support is **preliminary**: `pyproject.toml` pins `faster-qwen3-tts` to the `Victor1890/faster-qwen3-tts@feat/mlx-silicon` fork branch (commit `b2ceab8`), not upstream. Re-verify on real Apple Silicon hardware before depending on it. Track upstream PR #119.

## Architecture Overview

### Component hierarchy

```
FastAPI app  (main.py)
└─ SessionManager  (session_manager.py)        owns the handler dict + reconnection grace pool
   └─ SessionHandler  (session.py)             one per WebSocket connection — transport only
      └─ Pipeline  (pipeline.py)               lazy-built once both callbacks are registered
         ├─ SileroVADEngine  (engine/silero_vad.py)
         ├─ SpeechToText     (engine/stt.py)
         ├─ HallucinationFilter (engine/filters.py)
         ├─ LLMEngine          (engine/llm.py)
         ├─ TextToSpeech       (engine/tts.py)
         ├─ EchoCanceller      (engine/echo_canceller.py)
         └─ ConversationManager (engine/conversation.py)
```

### How the pieces fit

- **`main.py`** is the FastAPI app. It owns one global `SessionManager`, the lifespan handler (graceful shutdown), and the WebSocket endpoint. A per-connection `asyncio.Semaphore(2)` bounds concurrent audio handlers and drops frames when the pipeline falls behind — dropped frames trigger an `overloaded` message back to the client.
- **`SessionHandler`** owns no engines. It lazily builds a `Pipeline` (via `build_pipeline`) once both `set_handle_tts()` and `set_handle_audio()` callbacks are registered. All engine construction happens in one composition root inside `pipeline.py`.
- **`Pipeline`** owns orchestration: the VAD state machine, STT calls, the hallucination-filter gate, LLM streaming, TTS streaming, barge-in. It owns one `SessionState` (`IDLE → LISTENING → THINKING → SPEAKING → IDLE`).
- **`SessionManager`** handles the full connection lifecycle:
  - **`ManagedSession`** pairs each handler with its WebSocket `close_callback`, so graceful shutdown actually closes sockets.
  - **`DisconnectedSession`** is a grace-period pool: a reconnecting `session_id` reattaches its old session within `reconnect_grace_period_s` (default 30s).
  - **`SessionConflictError`** is raised if a `session_id` collides with an active connection — reconnect/create can never silently orphan a running session.

> Three lazy imports (`session_manager.py`, `session.py`, `pipeline.py`) avoid circular imports and import-time CUDA loading. They are intentional — see [`AGENTS.md`](AGENTS.md) before "cleaning them up."

### Request flow — one turn

```
1. client connects:  GET /ws/transcriptions/{session_id}
2. client streams 24kHz float32 PCM binary frames
3. EchoCanceller        — correlate against TTS reference buffer, drop if echo
4. SileroVAD            — IDLE ──JUST_STARTED──▶ LISTENING
                        (flush pre-roll, start accumulating)
                        during speech: fire partial_transcription every partial_interval_ms
                        LISTENING ──JUST_ENDED──▶  emit completed phrase audio
5. Noise gate          — drop if max amplitude < 0.01
6. Faster-Whisper STT  — transcribe (24kHz ─▶16kHz resample) ─▶ TranscriptionResult
7. HallucinationFilter — drop if low-confidence / repeated / known-artifact
8. emit full_transcription  ─▶ ConversationManager records user turn ─▶ THINKING
9. LLMEngine.generate_stream() ─▶ emit chunk_response per token ─▶ FullResponse
                          (aborted if interrupt_event set)
10. TextToSpeech.synthesize_stream() ─▶ SPEAKING
                          ─▶ stream binary float32 PCM chunks to client
                          ─▶ store each chunk in EchoCanceller reference buffer
11. TTS done ─▶ ConversationManager records assistant turn ─▶ IDLE
```

**Barge-in:** if VAD reports `JUST_STARTED` while the pipeline is in `THINKING` or `SPEAKING`, `interrupt()` fires — the interrupt `asyncio.Event` is set, the LLM/TTS streams break out of their loops, an `Interrupted` message is sent, and the pipeline returns to `IDLE` ready for the new utterance.

## WebSocket Protocol

Path: **`/ws/transcriptions/{session_id}`** — `{session_id}` is client-chosen. Collision with an active session closes the socket with code `4409 Session already active`.

### Client → Server

| Direction | Type    | Format                                                                |
| --------- | ------- | --------------------------------------------------------------------- |
| Client→Sv | Audio   | Binary WebSocket frames: `float32` PCM, **24 kHz**, **mono**. Use an `AudioWorklet` for stable timing. |

### Server → Client

All server→client text frames are one of seven Pydantic models, identified by `type`:

| `type`                    | Fields                                   | When                                              |
| ------------------------- | ---------------------------------------- | ------------------------------------------------- |
| `partial_transcription`   | `text`, `confidence`                     | During speech, every `stt.partial_interval_ms`    |
| `full_transcription`      | `text`, `confidence`                     | Speech ended and STT produced a non-empty result  |
| `chunk_response`          | `text`, `done`                           | Per LLM token while streaming                     |
| `full_response`           | `text`, `latency_ms`, `done`             | LLM stream finished                               |
| `interrupted`             | *(none)*                                 | User barge-in aborted the response                |
| `error`                   | `code`, `message`, `retryable`           | Any pipeline failure                              |
| `overloaded`              | *(none)*                                 | Server dropping audio frames under backpressure  |

Additionally, the server sends **binary** frames containing `float32` PCM @24kHz TTS audio chunks during `SPEAKING`.

### Error codes

`ErrorMessage.code` values (see [`errors.py`](src/errors.py)):

| Code             | Meaning                                | Retryable |
| ---------------- | -------------------------------------- | --------- |
| `llm_timeout`    | LLM request timed out                  | true      |
| `llm_error`      | LLM call/stream failed                 | true      |
| `stt_error`      | Transcription failed                   | `true`    |
| `tts_error`      | TTS synthesis failed                   | true      |
| `internal_error` | Uncaught error in the WebSocket loop   | false     |

## REST Endpoints

| Method | Path                                  | Description                                                     |
| ------ | ------------------------------------- | --------------------------------------------------------------- |
| `GET`  | `/health`                             | `{"status": "ok", "device": "cuda"}` — server health check     |
| `WS`   | `/ws/transcriptions/{session_id}`     | Voice assistant WebSocket (see [Protocol](#websocket-protocol)) |

That's the entire surface on `main`. If you see a `/stats` endpoint documented elsewhere (e.g. `docs/server.md`), it's stale — only `/health` exists today.

## Configuration

All settings are frozen dataclasses in [`config.py`](src/config.py). There is **no `.env` parsing and no runtime mutation** — edit the defaults in source, or construct your own `AppConfig` and pass it to `SessionManager`. The root is `AppConfig`; child groups: `AudioConfig`, `SileroVADConfig`, `STTConfig`, `EchoCancellerConfig`, `FilterConfig`, `LLMConfig`, `TTSConfig`, `LatencyConfig`.

### Server

| Setting                     | Default     | Description                              |
| --------------------------- | ----------- | ---------------------------------------- |
| `AppConfig.host`            | `"0.0.0.0"` | Bind address                             |
| `AppConfig.port`            | `4000`      | Server port                              |
| `AppConfig.reconnect_grace_period_s` | `30.0` | Reconnect window before a dropped session is evicted |

### Audio

| Setting                  | Default  | Description                          |
| ------------------------ | -------- | ------------------------------------ |
| `AudioConfig.sample_rate` | `24000`  | Browser capture rate (sent over WS)  |
| `AudioConfig.channels`   | `1`      | Mono                                 |
| `AudioConfig.dtype`      | `"float32"` | Audio sample format                |

### Silero VAD

| Setting                        | Default | Description                                          |
| ------------------------------ | ------- | ---------------------------------------------------- |
| `SileroVADConfig.threshold`    | `0.65`  | Speech probability threshold                          |
| `SileroVADConfig.min_speech_ms`| `100`   | Speech must hold this long to confirm `JUST_STARTED` |
| `SileroVADConfig.min_silence_ms` | `400` | Silence must hold this long to confirm `JUST_ENDED`|
| `SileroVADConfig.echo_cooldown_ms` | `500` | Pre-roll / cooldown after a speech segment         |
| `SileroVADConfig.pre_roll_chunks` | `3`   | Chunks buffered before speech confirmation           |

### Speech-to-Text (Faster-Whisper)

| Setting                            | Default        | Description                                       |
| ---------------------------------- | -------------- | ------------------------------------------------- |
| `STTConfig.model_size`             | `"base"`       | Whisper model variant                             |
| `STTConfig.device`                 | `"auto"`        | `"cuda"`, `"cpu"`, or `"auto"` (detect)           |
| `STTConfig.language`               | `"en"`         | Language hint                                     |
| `STTConfig.beam_size`              | `1`            | Decoder beam size                                 |
| `STTConfig.partial_interval_ms`    | `800`          | Min interval between partial transcriptions       |
| `STTConfig.enable_partial`         | `True`         | Emit partial transcriptions during speech         |

### EchoCanceller

| Setting                                | Default | Description                                |
| -------------------------------------- | ------- | ------------------------------------------ |
| `EchoCancellerConfig.buffer_ms`        | `1000`  | TTS reference buffer window                |
| `EchoCancellerConfig.similarity_threshold` | `0.6` | RMS-ratio above which mic audio is echo   |
| `EchoCancellerConfig.enabled`          | `True`  | Toggle echo cancellation                   |

### Hallucination Filter

| Setting                       | Default | Description                                            |
| ----------------------------- | ------- | ------------------------------------------------------ |
| `FilterConfig.min_confidence` | `0.3`   | Drop STT output below this confidence                   |
| `FilterConfig.max_repetition` | `3`     | Max identical recent transcriptions before dropping   |
| `FilterConfig.enabled`        | `True`  | Toggle the filter                                      |

Plus a built-in `KNOWN_ARTIFACTS` list ("thank you for watching", "subscribe", etc.) that's always blocked — see `engine/filters.py`.

### LLM (OpenAI-compatible)

| Setting                    | Default                          | Description                              |
| -------------------------- | -------------------------------- | ---------------------------------------- |
| `LLMConfig.provider`       | `"openai"`                       | Only OpenAI-compatible is implemented    |
| `LLMConfig.model_id`       | `"google/gemma-4-e2b"`          | Model identifier sent to the LLM server  |
| `LLMConfig.base_url`        | `"http://localhost:1234"`       | LLM API base URL                         |
| `LLMConfig.api_key`         | `"lm-studio-api-key"`           | Bearer token (see Security note below)   |
| `LLMConfig.temperature`     | `0.8`                            | Sampling temperature                     |
| `LLMConfig.timeout_s`      | `30.0`                           | Per-request timeout                      |
| `LLMConfig.system_prompt`  | contents of `prompts/teachers/emma.txt` | Persona prompt (loaded at startup) |

The persona system prompt currently ships as [`src/prompts/teachers/emma.txt`](src/prompts/teachers/emma.txt) — Emma, an English teacher for adults A2→B2. Load path is hardcoded in `_read_system_prompts`; changing persona means editing the file or the `field(default_factory=…)`.

### Text-to-Speech (faster-qwen3-tts)

| Setting                            | Default                                 | Description                              |
| ---------------------------------- | --------------------------------------- | ---------------------------------------- |
| `TTSConfig.model_id`               | `"Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice"` | HF model id                              |
| `TTSConfig.speaker`                | `"Serena"`                              | Custom-voice speaker                     |
| `TTSConfig.language`               | `"English"`                             | Synthesis language                       |
| `TTSConfig.sample_rate`            | `24000`                                 | Output rate                              |
| `TTSConfig.max_audio_length_ms`    | `8000`                                  | Max audio length per synthesis           |
| `TTSConfig.temperature`            | `0.8`                                   | Sampling temperature                     |
| `TTSConfig.top_k`                  | `50`                                    | Top-k sampling                           |
| `TTSConfig.chunk_size`              | `8`                                     | Codec steps per streamed chunk           |

Device is auto-selected via `faster-qwen3-tts`'s `get_optimal_device()` (returns `"mps"` on Apple Silicon, `"cuda"` if available, else `"cpu"`).

### Latency targets

These are documentation-only budgets in `LatencyConfig` — they are **not enforced** anywhere in the pipeline. Stated targets, not measured gates.

| Setting                | Default | Target stage |
| ---------------------- | ------- | ------------ |
| `vad_ms`               | `50`    | VAD          |
| `stt_ms`               | `400`   | STT          |
| `llm_ms`               | `300`   | LLM (TTFT)   |
| `tts_ms`               | `300`   | TTS (TTFA)   |
| `total_ms`             | `1000`  | End-to-end   |

## Project Structure

```
backend/
├── pyproject.toml                build, deps, tooling config (ruff, mypy, pytest)
├── setup.sh / setup_windows.bat one-command install + model predownload
├── AGENTS.md                     working-on-this-repo guide — read before editing
├── CONTRIBUTING.md               dev setup, tests, style
├── CHANGELOG.md                  Keep a Changelog
├── src/                          ← source lives here, not repo-root src/
│   ├── __main__.py               entry point: `python -m src`
│   ├── main.py                   FastAPI app, WS endpoint, lifespan
│   ├── session.py                SessionHandler — transport only
│   ├── session_manager.py        SessionManager — lifecycle + grace pool
│   ├── pipeline.py               Pipeline — VAD→STT→LLM→TTS orchestrator
│   ├── config.py                 Frozen dataclass config tree
│   ├── models.py                 7 Pydantic WebSocket message models
│   ├── errors.py                 ErrorCode enum
│   ├── prompts/teachers/emma.txt system prompt persona
│   └── engine/
│       ├── protocols.py          VADEngine/STTEngine/LLMEngine/TTSEngine Protocols + VADResult/TranscriptionResult
│       ├── silero_vad.py         Silero VAD (the only VAD backend)
│       ├── stt.py                Faster-Whisper STT
│       ├── llm.py                OpenAI-compatible streaming client
│       ├── tts.py                faster-qwen3-tts (the only TTS backend)
│       ├── echo_canceller.py     RMS-correlation echo detection
│       ├── filters.py            HallucinationFilter
│       └── conversation.py       ConversationManager + ConversationState
├── tests/
│   ├── test_pipeline_unit.py     multi-session isolation regression suite (mocked)
│   ├── test_errors.py             ErrorCode behavior (mocked)
│   ├── test_filters.py            HallucinationFilter (mocked)
│   ├── test_reconnection.py       SessionManager grace pool (mocked)
│   ├── test_pipeline.py           integration — needs GPU + LLM
│   ├── test_full_pipeline.py     integration — needs GPU + LLM
│   ├── test_llm.py                integration — currently broken (see Dev notes)
│   ├── test_stt.py                integration — currently broken (see Dev notes)
│   ├── test_tts.py                integration — needs GPU
│   └── test_vad.py                manual — `python tests/test_vad.py` w/ a recording
├── docs/
│   ├── README.md                  module docs index (note: partly stale — see server.md)
│   ├── config.md
│   ├── engine.md
│   ├── server.md
│   └── tests.md
└── scripts/
    └── release.py
```

## Development

### Setup

```bash
git clone https://github.com/Victor1890/dundie.git
cd dundie/backend
./setup.sh         # macOS / Linux  —  or setup_windows.bat
source .venv/bin/activate
uv sync --extra dev
pre-commit install
```

### Run

```bash
python -m src                             # entry point (from backend/)
# or, for live reload during development:
uv run uvicorn main:app --reload --port 4000
```

### Tests

Two tiers — keep them straight:

```bash
# Unit tests — mocked engines, no GPU, no live LLM. Fast, hermetic.
pytest tests/test_pipeline_unit.py tests/test_errors.py tests/test_filters.py tests/test_reconnection.py

# Integration tests — need a GPU and/or LLM server at localhost:1234
pytest tests/test_pipeline.py tests/test_full_pipeline.py tests/test_tts.py
python tests/test_vad.py     # manual — needs a real audio file in recordings/
```

> **`tests/test_llm.py` and `tests/test_stt.py` are currently broken** (pre-existing, not recently introduced). `test_llm.py` calls a `generate()` method that doesn't exist (the real method is `generate_stream()`); `test_stt.py` asserts on `TranscriptionResult` fields that aren't on the type. Don't add a third broken-test carryover — if you touch `llm.py`, `stt.py`, or `engine/protocols.py`, fix them in the same change. See [`AGENTS.md`](AGENTS.md) § "Currently broken".

### Quality gates

```bash
ruff check . && ruff format .     # lint + format
mypy src                          # type check
pytest                            # (run the unit tier first)
```

Pre-commit runs `ruff --fix`, `ruff-format`, `mypy`, plus standard whitespace endings — config in [`.pre-commit-config.yaml`](.pre-commit-config.yaml). Conventional Commits (`feat:`, `fix:`, `refactor:`, …) is the house commit style.

### Adding a new engine backend

The four `Protocol`s in [`engine/protocols.py`](src/engine/protocols.py) are the contract:

```python
class VADEngine(Protocol):  ...
class STTEngine(Protocol):  ...
class LLMEngine(Protocol):  ...
class TTSEngine(Protocol):  ...
```

Implement the Protocol, construct it from the relevant `*Config` in `pipeline.py`'s composition root, and drop it in. Don't special-case new backends inside `pipeline.py` — that's exactly why the Protocols exist.

## Known Limitations & Security

This is a self-hosted project under active development. On `main` today:

- **Hardcoded LLM API key.** `config.py` ships `LLMConfig.api_key = "lm-studio-api-key"` as a default. No `.env.example` exists yet. Override this in source before exposing the server.
- **WebSocket endpoint has no authentication.** Anyone who can reach the port can open a session.
- **CORS is wide open.** `main.py` sets `allow_origins=["*"]` with `allow_credentials=True` — an invalid, spec-rejected combination. Lock down origins before production.
- **No rate limiting** on new WebSocket connections.
- **No max-frame-size check** on incoming binary audio — oversized payloads can exhaust memory.
- **Session reconnection is not bound to the original client.** `SessionManager`'s grace pool resumes a session by `session_id` alone; nothing ties that id back to whoever opened it. Anyone who can guess or observe the id can hijack a session inside the grace window.

For the full maintenance-context (lazy-import rationale, session-isolation guarantees, history of removed RMS-VAD / `qwen-tts` backends, stale tracks in `CHANGELOG.md` and `docs/`), read [`AGENTS.md`](AGENTS.md) before opening a PR.

## Architecture decision records

Why Silero (not RMS/WebRTC)? Why `faster-qwen3-tts` (single TTS)? Why 24kHz? The rationale for removing RMS VAD and `qwen-tts` lives in the project history and [`AGENTS.md`](AGENTS.md) § "Known landmines" — an `docs/adr/` dir is tracked in [`TODO.md`](TODO.md) but not yet written. If you're adding a backend, the Protocols are the intended seam; don't fork orchestration in `pipeline.py`.

## Contributing

See [`CONTRIBUTING.md`](CONTRIBUTING.md) for dev setup, test tiers, PR process, and commit conventions, and [`AGENTS.md`](AGENTS.md) for codebase context every contributor must know. The non-negotiable rule: **one `Pipeline` per WebSocket connection, no shared mutable state across connections.**

## Support

Open a GitHub issue at <https://github.com/Victor1890/dundie> with steps to reproduce, expected vs actual behavior, and relevant server logs.