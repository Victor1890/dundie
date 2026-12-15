# AGENTS.md

This file gives Claude (or any AI coding agent) the context needed to work safely and
effectively in this repository. Read this before making changes. This file reflects the
actual state of `feat/improve-arch` as of commit `bcbfedb` (HEAD) — verify against current
code if it's been a while, since this project has a history of docs drifting from reality.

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
scripts/setup-duplex.sh          # PersonaPlex: patched moshi.cpp + models into ~/.cache/dundie-duplex (or $DUPLEX_HOME)
python -m app                    # entry point, from backend/ (see repo layout below)
pytest                           # full suite — test_llm.py and test_stt.py currently fail, see below
ruff check . && ruff format .
mypy app
```

Verify these against `pyproject.toml` directly before trusting them — `pytest` markers
for unit-vs-integration splitting aren't confirmed configured as of this writing even
though `test_pipeline_unit.py`/`test_errors.py`/`test_filters.py`/`test_reconnection.py`
are written to not require GPU/live services.

## Repo layout

Source lives under `backend/app/`, not repo-root `app/`. Confirm your working directory
before running anything path-relative.

```
backend/app/
├── main.py                  FastAPI app, lifespan, mounts routers + /health, /api/version
├── api/
│   └── routes.py            public_router + private_router aggregator (psm-style)
├── common/
│   ├── openapi.py           custom_openapi — strips default Pydantic 422 schema noise
│   ├── security.py          APIKeyCookie scheme for Swagger lock icon + dependency injection
│   ├── schemas/
│   │   └── base.py          ErrorDetail, ErrorResponse, create_error_response (psm shape)
│   ├── swagger/
│   │   └── responses.py     Standard error response dicts for endpoint `responses=`
│   └── exceptions/
│       ├── __init__.py      register_exception_handlers(app) — wires global handlers
│       └── handlers.py      http/validation/generic exception handlers
├── domains/
│   ├── auth/
│   │   ├── router.py        public_route (register/login) + private_route (/me, /logout)
│   │   ├── service.py       AuthService: create_jwt, verify_token (Cookie), get_user_logged
│   │   ├── jwt.py           create_jwt / verify_token free functions
│   │   └── deps.py          verify_ws_cookie (WS-specific, cookie-based)
│   ├── users/
│   │   ├── schema.py        RegisterRequest, LoginRequest, TokenResponse, UserResponse
│   │   ├── service.py       get_user_service FastAPI dep (yields UserRepository)
│   │   └── repository.py    UserRepository: get_by_uuid, get_by_email, create (async)
│   └── session/
│       ├── router.py        private_route: POST /sessions (REST) + WS /ws/transcriptions
│       ├── service.py       SessionService + get_session_manager() lazy singleton
│       ├── schema.py        SessionResponse(session_id, status)
│       ├── handler.py       SessionHandler — per-WS transport, lazy-builds Pipeline
│       ├── manager.py       SessionManager — lifecycle + grace pool + one-session-per-user lock
│       └── repository.py    create_db_session, save_message, close_db_session (async)
├── db/
│   ├── database.py          Async SQLAlchemy engine + get_db dep
│   └── models/
│       ├── __init__.py      re-exports Base, User, Session, Message
│       ├── base.py          DeclarativeBase + shared id/uuid/created_at/updated_at/deleted_at
│       ├── user.py          User ORM
│       ├── session.py       Session ORM
│       └── message.py       Message ORM
├── pipeline.py              Pipeline — VAD→STT→LLM→TTS orchestrator, ~316 lines
├── config.py                Frozen dataclass config tree (AppConfig root)
├── models.py                9 Pydantic WS message models — ALL used via model_dump()
├── errors.py                ErrorCode enum for structured error taxonomy
├── prompts/
│   ├── teachers/emma.txt    System prompt, loaded at config time
│   └── grammar/analyze.txt  Grammar analysis prompt
└── core/
    ├── protocols.py         VADEngine/STTEngine/LLMEngine/TTSEngine Protocols + shared types
    ├── silero_vad.py        Silero neural VAD — the ONLY VAD backend
    ├── stt.py               Faster-Whisper STT
    ├── llm.py               OpenAI-compatible streaming LLM client
    ├── grammar.py           Grammar analysis engine (GrammarAnalyzer)
    ├── tts.py               faster-qwen3-tts — the ONLY TTS backend, CUDA only
    ├── echo_canceller.py    RMS-correlation echo detection
    ├── filters.py           HallucinationFilter — runs on STT output before LLM
    └── conversation.py      Turn history + conversation state machine
```

## Architecture — how the pieces fit

```
FastAPI app (main.py)
  ├─ public_router + private_router (api/routes.py)
  │    ├─ auth: register, login (public) + /me, /logout (private, cookie-auth)
  │    └─ session: POST /sessions (private, cookie-auth) — creates session for logged user
  ├─ session router (domains/session/router.py) — mounted directly in main.py
  │    └─ WS /ws/transcriptions — cookie auth, joins session created via POST /sessions
  ├─ SessionManager (domains/session/manager.py) — lazy singleton via get_session_manager()
  │    └─ SessionHandler (domains/session/handler.py) — one per session, lazy-builds Pipeline
  └─ Pipeline (pipeline.py) — VAD→STT→LLM→TTS, built when WS sets callbacks
```

**Two-step session flow:**
1. `POST /api/v1/sessions` (cookie-authed) → `SessionService.create_session(user_uuid)` →
   generates UUID, creates DB `Session` row, registers `SessionHandler` in `SessionManager`
   (no Pipeline yet — no callbacks set) → returns `SessionResponse(session_id, status)`.
2. `/ws/transcriptions` (cookie-authed WS) → `get_active_by_user(user_uuid)` → if no session:
   **4404** "POST /api/v1/sessions first" → if found: set callbacks (Pipeline builds now) →
   send `SessionReady` → audio loop. One-session-per-user lock enforced at `POST /sessions`.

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
  - `get_active_by_user(user_uuid)` — reverse index returning the active session_id for a
    user, used by the WS handler to find the session created via `POST /sessions`.
  - Lazy singleton via `get_session_manager()` in `domains/session/service.py` — NOT
    initialized in lifespan. Created on first `POST /sessions` or WS connect.

## Lazy imports — intentional, not accidental

Three lazy imports exist specifically to avoid circular imports / early CUDA loading:
- `domains/session/manager.py` lazy-imports `SessionHandler` inside `create()`.
- `domains/session/handler.py` lazy-imports `build_pipeline`/`SessionState`/callbacks inside
  `_try_build_pipeline()`.
- `pipeline.py` lazy-imports `SileroVADEngine` inside `__init__()` — avoids loading CUDA
  at module import time.

Don't "clean these up" into top-level imports without understanding why they're lazy —
you'll likely reintroduce the circular import or an import-time CUDA load.

## WebSocket protocol

All 9 message models in `models.py` are actively used via `.model_dump()` — not dead
code. `ErrorMessage` carries a typed `ErrorCode` (`llm_timeout`, `llm_error`, `stt_error`,
`tts_error`, `internal_error`) plus `retryable: bool`. `Overloaded` is sent on backpressure
(`domains/session/router.py`), not just logged. `SessionReady` is sent after WS joins an
existing session to inform the client of the session UUID. `GrammarInsight` carries grammar
corrections and vocabulary suggestions from the grammar analyzer. If you add a new message
type, add a model for it in the same change — don't add a raw dict.

**Session flow (two-step):**
1. **`POST /api/v1/sessions`** (private, cookie-authed) → creates session, returns `session_id`.
2. **`/ws/transcriptions`** (WS, cookie-authed) → looks up session by `user_uuid` via
   `get_active_by_user()` → if found: sets callbacks, sends `SessionReady`, starts audio loop.
   If not found: close 4404.

**One-session-per-user lock:** enforced at `POST /sessions` → 409 if user already has active session.
WS endpoint only checks: session exists (4404 if not). Lazy singleton `SessionManager` is
NOT initialized in lifespan — created on first `POST /sessions` or WS connect.

## Conventions & style

- Type hints everywhere; run `mypy` before considering work done.
- `logging`, never `print()`.
- Frozen dataclasses for config (`config.py`); don't make config mutable.
- Protocols (`core/protocols.py`) over concrete-type coupling for VAD/STT/LLM/TTS. New
  backend for any engine → implement the Protocol, don't special-case in `pipeline.py`.
- Every WebSocket message goes through its Pydantic model, never a raw dict.
- Every failure path uses `ErrorMessage`/`ErrorCode`, never an ad hoc error dict.
- Every REST endpoint has `responses=` (error examples), `summary=`, `description=`.
  Use `COMMON_ERROR_RESPONSES` / `COMMON_GET_ERROR_RESPONSES` from `common/swagger/responses.py`
  as the base, override per-status for endpoint-specific messages.
- Error responses follow psm shape: `{"error": {"code", "message", "details"}}` via
  `common/schemas/base.py`. HTTPException/RequestValidationError/generic Exception all
  flow through global handlers in `common/exceptions/handlers.py`.
- Structural refactors and unrelated cleanup are separate commits (the actual git history
  here is a good model of this — see `c0ef296`, a standalone dead-code-deletion commit
  separate from the `Pipeline` extraction in `89a3238`).

## Currently broken — fix before adding new features that touch these

- **`test_llm.py`** — calls `engine.generate()`, which doesn't exist (`generate_stream()`
  is the actual method); asserts on `.text`/`.latency_ms`/etc. that don't exist either.
- **`test_stt.py`** — asserts on `TranscriptionResult.language` and
  `.audio_duration_ms`, neither of which exist on that type.

These are pre-existing, not something you introduced — but if you touch `llm.py`,
`stt.py`, or `core/protocols.py`, fix these in the same change rather than leaving a
third broken-test carryover in this project's history.

## Testing requirements — non-negotiable

- **Grep the whole repo, including `tests/`, for every call site before considering a
  signature change complete.** This project has broken tests via refactors more than
  once — don't add a third instance.
- **Unit tests use mocked engines**, no GPU/live server needed:
  `test_pipeline_unit.py`, `test_errors.py`, `test_filters.py`, `test_reconnection.py`,
  `test_auth_me.py`, `test_ws_auth.py`, `test_session_create.py`.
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
  (`package-dir = {"" = "app"}`, not `{"": "app"}`). `uv` can partially succeed despite
  this parse error, masking the root cause.
- **Reconnection + session hijacking:** `SessionManager`'s reconnection grace pool resumes
  a session by `session_id` alone. There is currently no auth tying reconnection to the
  original client — this is a known, flagged, unresolved risk. Revisit once auth exists.
- **Single-cookie one-session-per-user lock:** `auth_token` JWT carries only `user_uuid`
  (`sub`). The WS handler looks up active sessions by `user_uuid` via
  `SessionManager.get_active_by_user()`. Second WS connect for same user → 4409. This
  design breaks when multi-session-per-user is needed — the server can't distinguish
  WHICH session to resume. Add second `session_token` cookie or `sid` JWT claim before
  lifting the one-session lock.

## Security posture — verify directly, do not assume

Treat these as still outstanding unless you've personally confirmed otherwise by reading
`main.py`:
- ✅ **WebSocket authentication:** cookie-based (`auth_token`), verifies JWT on connect.
  One-session-per-user lock rejects duplicates with 4409.
- ✅ **REST authentication:** `private_router` protected by `Depends(AuthService.verify_token)`
  reads `auth_token` cookie. `/auth/me` returns `UserResponse`, `/auth/logout` clears cookie.
- ✅ **register/login** set `auth_token` cookie via `response.set_cookie()`.
- CORS is wide open: `main.py` sets `allow_origins=["*"]` with `allow_credentials=True`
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