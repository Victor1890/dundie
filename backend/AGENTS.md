# AGENTS.md

This file gives Claude (or any AI coding agent) the context needed to work safely and
effectively in this repository. Read this before making changes. This file reflects the
actual state of `main` as of commit `0a04ddd` (HEAD) — verify against current code if it's been
a while, since this project has a history of docs drifting from reality.

## Project overview

`dundie-voice` (package `dundie-backend`) is a real-time voice assistant backend. It is
a **self-hosted, open-source SaaS backend** — not a PyPI library. Users clone the repo or
run the Docker image; nobody `pip install`s this as a dependency.

Pipeline: browser mic → **Silero VAD** (sole VAD backend) → **Faster-Whisper STT** →
**HallucinationFilter** → **OpenAI-compatible LLM** → **faster-qwen3-tts** (sole TTS
backend, CUDA only), streamed back over a WebSocket. Target: sub-1s total latency.

## Setup & commands

```bash
./setup.sh                       # or setup_windows.bat — installs deps via uv, detects CUDA
python -m src                    # entry point, from backend/ (see repo layout below)
pytest                           # full suite — test_llm.py and test_stt.py currently fail, see below
ruff check . && ruff format .
mypy src
```

Verify these against `pyproject.toml` directly before trusting them — `pytest` markers
for unit-vs-integration splitting aren't confirmed configured as of this writing even
though `test_pipeline_unit.py`/`test_errors.py`/`test_filters.py`/`test_reconnection.py`
are written to not require GPU/live services.

## Repo layout

Source lives under `backend/src/`, not repo-root `src/`. Confirm your working directory
before running anything path-relative.

```
backend/src/
├── main.py                  FastAPI app, WS endpoint, lifespan (graceful shutdown implemented)
├── session.py                SessionHandler — transport-only, ~80 lines, lazy-builds Pipeline
├── pipeline.py                Pipeline — VAD→STT→LLM→TTS orchestrator, ~316 lines
├── session_manager.py         SessionManager — lifecycle + reconnection grace pool
├── config.py                  Frozen dataclass config tree (AppConfig root)
├── models.py                  7 Pydantic message models — ALL used via model_dump()
├── errors.py                  ErrorCode enum for structured error taxonomy
├── prompts/teachers/emma.txt  System prompt, loaded at config time
└── engine/
    ├── protocols.py           VADEngine/STTEngine/LLMEngine/TTSEngine Protocols + shared types
    ├── silero_vad.py          Silero neural VAD — the ONLY VAD backend
    ├── stt.py                 Faster-Whisper STT
    ├── llm.py                 OpenAI-compatible streaming LLM client
    ├── tts.py                 faster-qwen3-tts — the ONLY TTS backend, CUDA only
    ├── echo_canceller.py      RMS-correlation echo detection
    ├── filters.py             HallucinationFilter — runs on STT output before LLM
    └── conversation.py        Turn history + conversation state machine
```

## Architecture — how the pieces fit

```
FastAPI app (main.py)
  └─ SessionManager (session_manager.py)
       └─ SessionHandler (session.py) — one per WebSocket connection, transport-only
            └─ Pipeline (pipeline.py) — lazy-built once both callbacks are set
                 ├─ VADEngine, HallucinationFilter, STTEngine, LLMEngine, TTSEngine
                 ├─ EchoCanceller, ConversationManager
```

- **`SessionHandler` owns no engines.** It lazily builds a `Pipeline` (via
  `build_pipeline`) once `set_handle_tts()` and `set_handle_audio()` are both called. All
  engine construction happens in one composition root inside `pipeline.py` — don't
  instantiate engine classes elsewhere, and don't reach into a global config object from
  inside an engine module.
- **`Pipeline` owns orchestration**: the VAD state machine, STT calls, the
  HallucinationFilter gate, LLM streaming, TTS streaming, barge-in/interrupt. `SessionState`
  (IDLE → LISTENING → THINKING → SPEAKING → IDLE) lives here — there is deliberately only
  one *transport* state enum here. `ConversationState` (conversation.py) is a separate,
  intentional enum for conversation-turn history — pipeline.py uses both. Don't duplicate
  `SessionState` (e.g. a `PipelineState`); that *would* be a bug. The two existing enums
  serve distinct concerns: SessionState = VAD/transport lifecycle, ConversationState =
  turn history.
- **One `SessionHandler`/`Pipeline` per WebSocket connection — always.** This was a
  historical critical bug (a single global handler shared across every connection, leaking
  VAD state/history/echo buffers between users). It's fixed. Never reintroduce shared
  mutable engine state across connections.
- **`SessionManager` handles the full connection lifecycle**, including:
  - `ManagedSession` — pairs a handler with its WebSocket close callback, so graceful
    shutdown can actually close sockets, not just clean up engine state.
  - `DisconnectedSession` — grace-period pool for reconnection (`reconnect_grace_period_s`,
    default 30s in `AppConfig`).
  - `SessionConflictError` — raised if a `session_id` collides with a still-active
    connection, so reconnect/create can never silently orphan a running session's engines.
    If you touch session creation logic, preserve this check.

## Lazy imports — intentional, not accidental

Three lazy imports exist specifically to avoid circular imports / early CUDA loading:
- `session_manager.py` lazy-imports `SessionHandler` inside `create()`.
- `session.py` lazy-imports `build_pipeline`/`SessionState`/callbacks inside
  `_try_build_pipeline()`.
- `pipeline.py` lazy-imports `SileroVADEngine` inside `__init__()` — avoids loading CUDA
  at module import time.

Don't "clean these up" into top-level imports without understanding why they're lazy —
you'll likely reintroduce the circular import or an import-time CUDA load.

## WebSocket protocol

All 7 message models in `models.py` are actively used via `.model_dump()` — not dead
code. `ErrorMessage` carries a typed `ErrorCode` (`llm_timeout`, `llm_error`, `stt_error`,
`tts_error`, `internal_error`) plus `retryable: bool`. `Overloaded` is sent on backpressure
(`main.py`), not just logged. If you add a new message type, add a model for it in the
same change — don't add a raw dict.

**Pending, not yet true on `main`:** the `stage2-architecture` branch has an unmerged
commit (`7bb37e8`) migrating these 7 models from Pydantic to stdlib dataclasses. On
`main`, they are still Pydantic — don't assume the dataclass migration is live unless
you've confirmed you're on that branch and it's actually merged.

## Conventions & style

- Type hints everywhere; run `mypy` before considering work done.
- `logging`, never `print()`.
- Frozen dataclasses for config (`config.py`); don't make config mutable.
- Protocols (`engine/protocols.py`) over concrete-type coupling for VAD/STT/LLM/TTS. New
  backend for any engine → implement the Protocol, don't special-case in `pipeline.py`.
- Every WebSocket message goes through its Pydantic model, never a raw dict.
- Every failure path uses `ErrorMessage`/`ErrorCode`, never an ad hoc error dict.
- Structural refactors and unrelated cleanup are separate commits (the actual git history
  here is a good model of this — see `c0ef296`, a standalone dead-code-deletion commit
  separate from the `Pipeline` extraction in `89a3238`).

## Currently broken — fix before adding new features that touch these

- **`test_llm.py`** — calls `engine.generate()`, which doesn't exist (`generate_stream()`
  is the actual method); asserts on `.text`/`.latency_ms`/etc. that don't exist either.
- **`test_stt.py`** — asserts on `TranscriptionResult.language` and
  `.audio_duration_ms`, neither of which exist on that type.

These are pre-existing, not something you introduced — but if you touch `llm.py`,
`stt.py`, or `engine/protocols.py`, fix these in the same change rather than leaving a
third broken-test carryover in this project's history.

## Testing requirements — non-negotiable

- **Grep the whole repo, including `tests/`, for every call site before considering a
  signature change complete.** This project has broken tests via refactors more than
  once — don't add a third instance.
- **Unit tests use mocked engines**, no GPU/live server needed:
  `test_pipeline_unit.py`, `test_errors.py`, `test_filters.py`, `test_reconnection.py`.
  Keep these fast and hermetic.
- **Integration tests need a live LLM server at `localhost:1234`** and/or GPU:
  `test_llm.py`, `test_pipeline.py`, `test_full_pipeline.py`, `test_stt.py`, `test_tts.py`,
  `test_vad.py` (manual — run via `python tests/test_vad.py`, needs a real audio file in `recordings/`).
- **`test_pipeline_unit.py` is the multi-session-isolation regression suite** — if you
  touch `SessionManager`, `SessionHandler`, or `Pipeline`, run it and don't weaken it.

## Known landmines / project history

- **RMS VAD and `qwen-tts` are fully removed.** Silero and `faster-qwen3-tts` are the
  sole backends for VAD and TTS respectively. Don't reintroduce dual-backend logic
  without a deliberate decision — check `CHANGELOG.md`/`docs/adr/` (if present) for why
  they were removed. Note: `CHANGELOG.md` currently still describes "Dual VAD engines"
  and "dual TTS backends" as if present — that's stale, not a signal to restore them.
- **Apple Silicon (MPS) is now supported** as of commit `0a04ddd`. `tts.py` selects the
  device via `get_optimal_device()` (returns `mps` on Apple Silicon), and `pyproject.toml`
  pins `faster-qwen3-tts` to the `Victor1890/faster-qwen3-tts@feat/mlx-silicon` fork branch
  — not upstream. MPS support lives in that fork branch until it lands upstream; verify the
  pin/branch before assuming stock upstream works.
- **`pyproject.toml` TOML syntax:** inline tables use `=`, not `:`, even for string keys
  (`package-dir = {"" = "src"}`, not `{"": "src"}`). `uv` can partially succeed despite
  this parse error, masking the root cause.
- **Reconnection + session hijacking:** `SessionManager`'s reconnection grace pool resumes
  a session by `session_id` alone. There is currently no auth tying reconnection to the
  original client — this is a known, flagged, unresolved risk. Revisit once auth exists.

## Security posture — verify directly, do not assume

Nothing in the current architecture (Pipeline extraction, SessionManager, error handling,
reconnection) implies auth, CORS lockdown, rate limiting, or frame-size validation have
been implemented — none of these appear anywhere in the most recent diagnostic of `main`.
Treat these as still outstanding unless you've personally confirmed otherwise by reading
`main.py`:
- No confirmed authentication on the WebSocket endpoint.
- CORS is wide open: `main.py:66-72` sets `allow_origins=["*"]` with `allow_credentials=True`
  — an invalid/spec-rejected combination. Lock down origins before production.
- No confirmed rate limiting on new connections.
- No confirmed max-frame-size check on incoming binary audio.
- **Hardcoded secret still present:** `config.py:73`, `api_key: str =
  "lm-studio-api-key"` as a `LLMConfig` default. No `.env.example` exists yet.

## Documentation hygiene

`README.md` is currently badly stale: references `vad.py`, "RMS VAD", `test_vad_compare.py`,
a `vad_type` config option, a `/stats` endpoint, and message type names — none of which
match current code. `CHANGELOG.md` similarly still describes dual VAD/TTS backends as
current features. If you change behavior that's documented anywhere, update the docs in
the same change — don't defer it, this project has deferred it multiple times already.

## What NOT to do

- Don't add a second backend for VAD or TTS without an explicit request.
- Don't leave a newly-added model, error code, or config field unused — wire it in, in
  the same change.
- Don't assume a plan, prior summary, or another branch's commit has landed on `main` —
  verify by reading the actual code and checking `git log`.
- Don't bundle unrelated changes (dead-code removal, formatting) into a refactor's diff.
- Don't reintroduce global/shared mutable state across WebSocket connections.
- Don't "clean up" the three intentional lazy imports without understanding why they
  exist first.