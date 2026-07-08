# Diagnostic — Current Codebase State

> Generated after Stage 2 merge (commit `f5f6647`).
> Reflects actual code on `main` branch, not what docs say.

---

## 1. Architecture Overview

```
backend/src/
├── __init__.py              # __version__ via importlib.metadata
├── __main__.py              # python -m src → uvicorn
├── main.py                  # FastAPI app, WebSocket endpoint, lifespan, graceful shutdown
├── session.py               # SessionHandler — transport-only (80 lines), delegates to Pipeline
├── session_manager.py       # SessionManager — per-connection lifecycle + reconnection pool
├── pipeline.py              # Pipeline — VAD→STT→LLM→TTS orchestrator (316 lines)
├── config.py                # Frozen dataclass config tree (AppConfig root)
├── models.py                # 7 Pydantic message models (used via model_dump())
├── errors.py                # ErrorCode enum for structured error taxonomy
├── prompts/
│   └── teachers/emma.txt    # System prompt (English teacher persona)
└── engine/
    ├── __init__.py           # "Core audio processing engines."
    ├── protocols.py          # SpeechState, VADResult, TranscriptionResult, 4 Protocols
    ├── silero_vad.py         # Silero neural VAD (sole VAD backend)
    ├── stt.py                # Faster-Whisper STT
    ├── llm.py                # OpenAI-compatible streaming LLM
    ├── tts.py                # faster-qwen3-tts only (sole TTS backend, CUDA only)
    ├── echo_canceller.py     # RMS-correlation echo detection
    ├── filters.py            # HallucinationFilter for STT output
    └── conversation.py       # Turn history + state machine
```

**Entry points:**
- `python -m src` → `__main__.py` → `uvicorn.run("main:app")`
- `uvicorn main:app` (if `src/` is on PYTHONPATH)

**Component hierarchy:**
```
FastAPI app (main.py)
  └─ SessionManager (session_manager.py)
       └─ SessionHandler (session.py) — one per WebSocket connection
            └─ Pipeline (pipeline.py) — lazy-built when both callbacks set
                 ├─ VADEngine (silero_vad.py)
                 ├─ HallucinationFilter (filters.py)
                 ├─ STTEngine (stt.py)
                 ├─ LLMEngine (llm.py)
                 ├─ TTSEngine (tts.py)
                 ├─ EchoCanceller (echo_canceller.py)
                 └─ ConversationManager (conversation.py)
```

**Key design:** `SessionHandler` is transport-only. It owns no engines — it lazily builds a `Pipeline` when both `set_handle_tts()` and `set_handle_audio()` are called. `Pipeline` owns all engine lifecycle and the VAD→STT→LLM→TTS orchestration.

---

## 2. Module Dependency Graph

Internal imports (A → B means A imports B):

```
main.py → config, session_manager, models, errors
session_manager.py → session (lazy), config
session.py → pipeline (lazy: build_pipeline, SessionState, callbacks), config
pipeline.py → config, engine.silero_vad, engine.stt, engine.llm, engine.tts,
              engine.conversation, engine.echo_canceller, engine.filters,
              errors, models
engine/protocols.py → (torch only, no internal deps)
engine/silero_vad.py → config, engine.protocols
engine/stt.py → config
engine/llm.py → config
engine/tts.py → (no config import, uses getattr on config object)
engine/echo_canceller.py → config
engine/filters.py → config, engine.protocols
engine/conversation.py → engine.llm (for ConversationTurn)
```

**Lazy imports (circular-avoidance):**
- `session_manager.py` lazy-imports `SessionHandler` inside `create()` — avoids circular dependency
- `session.py` lazy-imports `build_pipeline` inside `_try_build_pipeline()` — avoids circular dependency at module level
- `pipeline.py` lazy-imports `SileroVADEngine` inside `__init__()` — avoids loading CUDA at import time

---

## 3. External Dependencies

From `pyproject.toml`:

| Package | Version | Purpose |
|---------|---------|---------|
| `torch` | >=2.5,<3.0 | Neural network inference (VAD, STT, TTS) |
| `torchvision` | (any) | torch dependency |
| `torchaudio` | >=2.5,<3.0 | Audio resampling |
| `numpy` | >=1.26,<2.0 | Audio array operations |
| `fastapi[standard]` | (any) | WebSocket server |
| `uvicorn` | >=0.47,<1.0 | ASGI server |
| `httpx` | >=0.28,<1.0 | LLM API client |
| `faster-whisper` | >=1.2,<2.0 | STT engine |
| `faster-qwen3-tts` | >=0.2.6 | TTS engine (CUDA only) |
| `transformers` | >=4.57 | Model loading |
| `soundfile` | >=0.14,<1.0 | Audio file I/O (tests) |
| `onnxruntime` | >=1.16,<1.24 | Silero VAD backend |
| `pydantic` | >=2.0,<3.0 | Message models in models.py |

**Note:** `pydantic` is used by `models.py` (7 message models). On `stage2-architecture` branch, commit `7bb37e8` migrates models to stdlib dataclasses — pending merge.

**Removed deps** (no longer in code but referenced in old docs/CHANGELOG):
- `qwen-tts` — removed from pyproject.toml and tts.py
- `librosa` — removed from pyproject.toml and tts.py

---

## 4. Configuration Structure

All config is frozen dataclasses in `config.py`:

```
AppConfig
├── audio: AudioConfig (sample_rate=24000, channels=1, dtype="float32")
├── stt: STTConfig (model_size="base", device="auto", language="en", beam_size=1,
│                    partial_interval_ms=800, enable_partial=True)
├── vad: SileroVADConfig (threshold=0.65, min_speech_ms=100, min_silence_ms=400,
│                         echo_cooldown_ms=500, pre_roll_chunks=3)
├── llm: LLMConfig (provider="openai", model_id="google/gemma-4-e2b",
│                    base_url="http://localhost:1234", api_key="lm-studio-api-key",
│                    temperature=0.8, timeout_s=30.0, system_prompt=<from file>)
├── tts: TTSConfig (sample_rate=24000, model_id="Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice",
│                    speaker="Serena", language="English", chunk_size=8)
├── echo: EchoCancellerConfig (buffer_ms=1000, similarity_threshold=0.6, enabled=True)
├── filter: FilterConfig (min_confidence=0.3, max_repetition=3, enabled=True)
├── latency: LatencyConfig (vad_ms=50, stt_ms=400, llm_ms=300, tts_ms=300, total_ms=1000)
├── host: str = "0.0.0.0"
├── port: int = 4000
└── reconnect_grace_period_s: float = 30.0
```

**Notable:** `system_prompt` is loaded from `prompts/teachers/emma.txt` via `_read_system_prompts()`.

**Hardcoded secret:** `LLMConfig.api_key` defaults to `"lm-studio-api-key"` (config.py:63). No `.env.example` exists.

---

## 5. WebSocket Protocol

**Message models** (`models.py` — 7 Pydantic types, ALL used via `model_dump()`):

| Model | Type discriminator | Fields |
|-------|--------------------|--------|
| `PartialTranscription` | `"partial_transcription"` | `text`, `confidence` |
| `FullTranscription` | `"full_transcription"` | `text`, `confidence` |
| `ChunkResponse` | `"chunk_response"` | `text`, `done=False` |
| `FullResponse` | `"full_response"` | `text`, `latency_ms`, `done=True` |
| `Interrupted` | `"interrupted"` | (no extra fields) |
| `ErrorMessage` | `"error"` | `code`, `message`, `retryable` |
| `Overloaded` | `"overloaded"` | (no extra fields) |

**Actual messages sent:**

| Type | Sender | Fields |
|------|--------|--------|
| `"partial_transcription"` | pipeline.py:175 | `text`, `confidence` |
| `"full_transcription"` | pipeline.py:148 | `text`, `confidence` |
| `"chunk_response"` | pipeline.py:209 | `text`, `done=False` |
| `"full_response"` | pipeline.py:225 | `text`, `latency_ms`, `done=True` |
| `"interrupted"` | pipeline.py:297 | (no extra fields) |
| `"error"` | pipeline.py:213 (LLM), pipeline.py:272 (TTS), main.py:137 (internal) | `code`, `message`, `retryable` |
| `"overloaded"` | main.py:120 | (no extra fields) — sent on backpressure |

**ErrorCode values:** `llm_timeout`, `llm_error`, `stt_error`, `tts_error`, `internal_error`

**Client → Server:** Binary WebSocket frames containing `float32` PCM audio at 24kHz mono.

---

## 6. Pipeline Data Flow

```
Browser AudioWorklet
  │  float32 PCM, 24kHz, mono
  │  binary WebSocket frames
  ▼
main.py: receive_bytes()
  │  np.frombuffer → torch.Tensor
  │  semaphore(2) backpressure gate
  │  sends Overloaded() when dropping
  ▼
SessionHandler.handle_audio()
  │  delegates to Pipeline.process_audio()
  ▼
Pipeline.process_audio()
  │
  ├─ EchoCanceller.is_echo() → skip if echo
  │
  ├─ SileroVADEngine.process() → VADResult
  │   ├─ JUST_STARTED → SessionState.LISTENING
  │   │   └─ if THINKING/SPEAKING → interrupt()
  │   ├─ JUST_ENDED → noise gate → STT → HallucinationFilter
  │   │   ├─ filtered? → skip
  │   │   └─ pass → send full_transcription → generate_response()
  │   ├─ SPEAKING → periodic partial STT → send partial_transcription
  │   └─ SILENCE → SessionState.IDLE
  │
  ├─ generate_response()
  │   ├─ SessionState.THINKING
  │   ├─ LLMEngine.generate_stream() → send chunk_response per token
  │   │   └─ on error → send ErrorMessage(code=LLM_ERROR, retryable=True)
  │   ├─ send full_response with latency_ms
  │   └─ _stream_tts()
  │
  └─ _stream_tts()
      ├─ SessionState.SPEAKING
      ├─ TTSEngine.synthesize_stream() → audio chunks
      │   └─ on error → send ErrorMessage(code=TTS_ERROR, retryable=True)
      ├─ EchoCanceller.store_tts_audio()
      └─ send bytes to client
```

**State machines:**
- `SessionState` (pipeline.py): IDLE → LISTENING → THINKING → SPEAKING → IDLE
- `ConversationState` (conversation.py): IDLE → USER_SPEAKING → ASSISTANT_THINKING → ASSISTANT_SPEAKING → IDLE

---

## 7. Class & Type Inventory

| Class/Type | File | Role |
|------------|------|------|
| `AppConfig` | config.py | Root frozen config |
| `AudioConfig` | config.py | Audio capture settings |
| `SileroVADConfig` | config.py | Silero VAD params |
| `STTConfig` | config.py | STT params |
| `EchoCancellerConfig` | config.py | Echo cancellation params |
| `LLMConfig` | config.py | LLM params |
| `TTSConfig` | config.py | TTS params |
| `FilterConfig` | config.py | Hallucination filter params |
| `LatencyConfig` | config.py | Latency targets |
| `SpeechState` | engine/protocols.py | VAD state enum |
| `VADResult` | engine/protocols.py | VAD output |
| `TranscriptionResult` | engine/protocols.py | STT output |
| `VADEngine` | engine/protocols.py | VAD Protocol |
| `STTEngine` | engine/protocols.py | STT Protocol |
| `LLMEngine` | engine/protocols.py | LLM Protocol |
| `TTSEngine` | engine/protocols.py | TTS Protocol |
| `VADEngine` | engine/silero_vad.py | Silero VAD implementation |
| `SpeechToText` | engine/stt.py | Faster-Whisper implementation |
| `LLMEngine` | engine/llm.py | OpenAI-compatible implementation |
| `ConversationTurn` | engine/llm.py | LLM message dataclass |
| `TextToSpeech` | engine/tts.py | faster-qwen3-tts implementation |
| `TTSResult` | engine/tts.py | TTS output |
| `EchoCanceller` | engine/echo_canceller.py | Echo detection |
| `HallucinationFilter` | engine/filters.py | STT output filter |
| `ConversationManager` | engine/conversation.py | Turn history |
| `ConversationState` | engine/conversation.py | Conversation state enum |
| `Speaker` | engine/conversation.py | USER/ASSISTANT enum |
| `Turn` | engine/conversation.py | Conversation turn |
| `SessionState` | pipeline.py | Session state enum |
| `ResponseCallback` | pipeline.py | Send message Protocol |
| `AudioCallback` | pipeline.py | Send audio Protocol |
| `Pipeline` | pipeline.py | VAD→STT→LLM→TTS orchestrator |
| `ErrorCode` | errors.py | Machine-readable error codes |
| `SessionHandler` | session.py | Per-connection transport layer |
| `SessionConflictError` | session_manager.py | Duplicate session rejection |
| `ManagedSession` | session_manager.py | Handler + close callback |
| `DisconnectedSession` | session_manager.py | Grace-period pool entry |
| `SessionManager` | session_manager.py | Handler lifecycle + reconnection |

---

## 8. Known Issues & Technical Debt

### Broken tests

| File | Line | Issue |
|------|------|-------|
| `test_llm.py` | 42 | Calls `engine.generate()` — method doesn't exist (only `generate_stream()`) |
| `test_llm.py` | 43-45 | Accesses `result.text`, `result.latency_ms`, etc. — nonexistent attributes |
| `test_stt.py` | 57 | Accesses `result.language` — `TranscriptionResult` has no `language` field |
| `test_stt.py` | 60 | Accesses `result.audio_duration_ms` — `TranscriptionResult` has no such field |

### Dead code / stale references

| Item | Issue |
|------|-------|
| `pydantic` in pyproject.toml | Still listed as dependency, models.py uses it, but `stage2-architecture` branch has dataclass migration pending (commit `7bb37e8`) |
| README.md | Heavily stale — references `vad.py`, `RMS VAD`, `test_vad_compare.py`, `vad_type` config, `/stats` endpoint, wrong message types |
| CHANGELOG.md | Lines 13-15 describe "Dual VAD engines" and "Qwen3-TTS dual backends" — both removed |

### Hardcoded secret

`config.py:63` — `api_key: str = "lm-studio-api-key"` default in `LLMConfig`. No `.env.example` exists.

---

## 9. Test Coverage Status

| Test file | What it tests | Requires | Status |
|-----------|---------------|----------|--------|
| `test_vad.py` | Silero VAD on real audio | Audio file | Working |
| `test_stt.py` | STT transcription | GPU, audio file | **Broken** (bad field access) |
| `test_tts.py` | TTS batch + streaming | GPU, CUDA | Working (header stale) |
| `test_llm.py` | LLM generation | Live LLM server | **Broken** (calls nonexistent method) |
| `test_pipeline.py` | VAD→STT→LLM pipeline | GPU, audio file, LLM server | Working |
| `test_full_pipeline.py` | VAD→STT→LLM→TTS full loop | GPU, audio file, LLM server | Working |
| `test_pipeline_unit.py` | Pipeline with mocked engines | None (mocked) | **New** — no GPU needed |
| `test_errors.py` | ErrorCode + ErrorMessage | None | **New** |
| `test_filters.py` | HallucinationFilter | None | **New** |
| `test_reconnection.py` | SessionManager reconnection | None | **New** |

**Tests requiring external services:** `test_llm.py`, `test_pipeline.py`, `test_full_pipeline.py` need a running LLM server at `localhost:1234`.

**Tests requiring GPU:** `test_stt.py` (hardcoded `device="cuda"`), `test_tts.py`, `test_full_pipeline.py`.

**Unit tests with mocked engines:** `test_pipeline_unit.py` covers all message types, error paths, interrupt, shutdown, and SessionHandler delegation — runs without GPU or external services.

---

## 10. Git History

```
*   f5f64f4 Merge pull request #3 from Victor1890/stage2-architecture
|\
| * f8d6647 docs: add platform support section to README
| * 21fe0c5 feat: reconnection support with grace period
| * 0c4f0f3 feat: add hallucination filter for STT output
| * 3176697 feat: structured errors, backpressure, and graceful shutdown with WS close
| * 89a3238 refactor: extract Pipeline orchestrator from SessionHandler
| * c0ef296 chore: delete dead utils.py (is_apple_silicon had zero callers)
|/
* fad317d refactor: upgrade depds and update todo-list
*   120cf79 Merge pull request #2 from Victor1890/refactor/impl-stage-1
|\
| * 1a895cb feat: fix shared-session bug, add engine Protocols, drop legacy backends
|/
*   31e86b1 Merge pull request #1 from Victor1890/refactor/improve-arch
```

**Pending on `stage2-architecture`:** commit `7bb37e8` — "refactor: replace Pydantic models with dataclasses" (ahead 1 from merge point).
