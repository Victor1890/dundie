# Dundie-Voice Architecture Plan

> Target architecture for the `dundie-voice` backend, modeled on the
> psm-backend DDD pattern and adapted for a realtime voice pipeline.

---

## Directory tree

```
backend/
├── app/
│   ├── __init__.py
│   ├── __main__.py               # entry point: python -m app
│   ├── main.py                   # ~30 lines: app, CORS, sentry, exception handlers, include_router
│   │
│   ├── api/
│   │   ├── __init__.py
│   │   ├── routes.py             # public_router + private_router, prefix=/api/v1
│   │   └── deps.py               # get_db, current_user, get_container
│   │
│   ├── core/
│   │   ├── __init__.py
│   │   ├── config.py             # pydantic-settings BaseSettings → frozen AppConfig
│   │   └── container.py          # build_container(): THE composition root
│   │
│   ├── common/
│   │   ├── __init__.py
│   │   ├── exceptions/
│   │   │   ├── __init__.py
│   │   │   ├── errors.py         # ResourceNotFoundError, ExternalServiceError, ...
│   │   │   └── handlers.py       # register_exception_handlers(app)
│   │   ├── schemas/
│   │   │   ├── __init__.py
│   │   │   ├── base.py           # ErrorResponse, ErrorDetail, Pagination
│   │   │   └── ...
│   │   ├── security/
│   │   │   ├── __init__.py
│   │   │   ├── jwt.py            # create_jwt / verify_token
│   │   │   └── crypto.py         # token encrypt/decrypt (for external API tokens)
│   │   ├── swagger/
│   │   │   ├── __init__.py
│   │   │   └── responses.py     # COMMON_GET_ERROR_RESPONSES, create_not_found_response
│   │   └── utils/
│   │       └── string.py
│   │
│   ├── db/
│   │   ├── __init__.py
│   │   ├── database.py           # async engine + get_db dependency
│   │   ├── config.py             # soft-delete filter (with_loader_criteria)
│   │   ├── utils.py              # import_all_models()
│   │   ├── base_models.py        # id, uuid, created_at, updated_at, deleted_at
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   ├── base_models.py
│   │   │   ├── user.py           # User
│   │   │   ├── session.py        # Session (FK user_id)
│   │   │   └── message.py        # Message (FK session_id)
│   │   ├── migrations/           # alembic
│   │   │   ├── alembic.ini
│   │   │   ├── env.py
│   │   │   ├── script.py.mako
│   │   │   └── versions/
│   │   └── seed/
│   │
│   ├── domains/
│   │   ├── __init__.py
│   │   ├── auth/
│   │   │   ├── __init__.py
│   │   │   ├── router.py         # /api/v1/auth/login, /me, /logout, /voice-token
│   │   │   ├── service.py        # AuthService: JWT issue/verify, state sign/verify
│   │   │   ├── deps.py           # get_user_logged (Depends(verify_token))
│   │   │   └── schema.py
│   │   ├── sessions/
│   │   │   ├── __init__.py
│   │   │   ├── router.py         # REST + WS /api/v1/voice/{session_id}
│   │   │   ├── service.py        # SessionService (replaces SessionManager, DB-backed)
│   │   │   ├── repository.py     # SessionRepository (async CRUD)
│   │   │   ├── schema.py         # WS message Pydantic models (PartialTranscription, ...)
│   │   │   ├── enums.py          # SessionState, ConversationState
│   │   │   ├── handler.py        # SessionHandler (per-WS transport, owns Pipeline)
│   │   │   ├── pipeline.py       # Pipeline orchestrator — engines INJECTED
│   │   │   └── events.py         # StageEvent + EventBus
│   │   ├── conversations/
│   │   │   ├── __init__.py
│   │   │   ├── repository.py     # persists Turns → messages table
│   │   │   ├── service.py        # ConversationService
│   │   │   └── schema.py
│   │   ├── audio/
│   │   │   ├── __init__.py
│   │   │   ├── router.py         # POST /api/v1/transcribe, /synthesize (optional)
│   │   │   └── service.py
│   │   └── health/
│   │       ├── __init__.py
│   │       └── router.py         # /api/health, /api/readyz, /api/services
│   │
│   └── engine/
│       ├── __init__.py
│       ├── protocols.py          # VADBackend/STTBackend/LLMBackend/TTSBackend Protocols
│       ├── registry.py           # factory: config string → built backend instance
│       ├── voice_activity_detection.py   # class SileroVAD
│       ├── speech_to_text.py             # class FasterWhisperSTT
│       ├── openai_llm.py                 # class OpenAILLM
│       ├── text_to_speech.py             # class Qwen3TTS
│       ├── echo_canceller.py
│       └── hallucination_filter.py
│
├── prompts/
│   └── teachers/
│       └── emma.txt
├── tests/
├── docker-compose.yml            # postgres:16 + app service
├── Dockerfile
├── .env.example
├── alembic.ini
├── pyproject.toml
└── AGENTS.md
```

---

## Layering rules (the contract)

```
┌─────────────────────────────────────────────────────────┐
│ main.py  +  api/          ← FastAPI surface              │
│   routers (public_router, private_router)                │  public_router = auth + health + webhooks
│   private_router guarded by Depends(verify_token)        │  private_router = sessions, conversations, audio
├─────────────────────────────────────────────────────────┤
│ domains/                  ← business logic                │
│   auth, sessions, conversations, audio, health           │  knows db/ + engine/ + common/, NOT FastAPI
│   SessionHandler owns one Pipeline — never shared        │  WS endpoint lives here (router.py)
│   Pipeline receives backends via constructor (DI)        │
├─────────────────────────────────────────────────────────┤
│ engine/                   ← infra backends               │
│   protocols.py defines VADBackend/STTBackend/LLMBackend/  │  registry.py is the ONLY file that imports
│   TTSBackend                                              │  concrete engines (lazy, CUDA-safe)
├─────────────────────────────────────────────────────────┤
│ db/                       ← persistence                   │
│   models/ + migrations/ + database.py(get_db)             │  async SQLAlchemy, asyncpg, alembic
├─────────────────────────────────────────────────────────┤
│ core/  +  common/          ← cross-cutting                │
│   config, container (DI root), jwt, exceptions            │  pydantic-settings, custom errors + handlers
└─────────────────────────────────────────────────────────┘
```

**Dependency direction flows inward**: `api → domains → {db, engine, common, core}`.
`engine` never imports `domains`. `db` never imports `domains`.
`core/container.py` is the *only* place that wires concrete backends into a
`VoiceContainer`, built once at lifespan.

---

## Key decisions

| Decision | Choice |
|---|---|
| Source root | `app/` only (no `src/`) — entry `python -m app` from Phase 0 |
| Layering | `api → domains → {db, engine, common, core}`, composition root in `core/container.py` |
| Database | PostgreSQL async (asyncpg + SQLAlchemy async + alembic) |
| Multi-tenant | Yes — `User` table, `sessions`/`messages` FK to `user_id`, JWT carries `user_uuid` |
| Engine Protocols | Renamed: `VADBackend/STTBackend/LLMBackend/TTSBackend` |
| Engine concretes | Renamed: `SileroVAD`, `FasterWhisperSTT`, `OpenAILLM`, `Qwen3TTS` |
| Engine filenames | Generic: `voice_activity_detection.py`, `speech_to_text.py`, `openai_llm.py`, `text_to_speech.py` |
| Engine wiring | `registry.py` factory (config-driven) + `container.py` DI root; `Pipeline` constructor-injected |
| WS location | `domains/sessions/router.py` (moved out of `main.py`) |
| EventBus | `pipeline.py` emits `StageEvent`s; WS sender + persistence + metrics subscribe |
| Auth | JWT (PyJWT) for REST + short-lived WS handshake token bound to `user_uuid` |
| Exception handling | Custom errors + handlers mirroring psm-backend pattern |
| Phasing | 6 phases, each a standalone green-test commit |

---

## Request flow (WS — the hot path)

```
client mic
   │ bytes over WebSocket
   ▼
api/routes.py → domains/sessions/router.py  (WS endpoint, auth via handshake token)
   │
   │ SessionService.create(session_id, user)
   │     → SessionRepository.insert() (DB row, owned by user_id)
   │     → builds SessionHandler with VoiceContainer's engine backends injected
   ▼
SessionHandler (domains/sessions/handler.py)          ← per-WS, owns Pipeline
   │
   ▼
Pipeline (domains/sessions/pipeline.py)               ← orchestrator
   │  VAD → STT → HallucinationFilter → LLM → TTS
   │  emits StageEvent into EventBus
   │
   ├──► EventBus subscriber: WS sender (on_message/on_audio)
   ├──► EventBus subscriber: ConversationRepository.append_turn() (fire-and-forget queue)
   ├──► EventBus subscriber: metrics / sentry spans
   └──► EventBus subscriber: debug logger
```

## Request flow (REST — control plane)

```
browser
   │  GET /api/v1/sessions/{uuid}/messages
   ▼
api/routes.py → private_router (Depends(verify_token))
   │
   ▼
domains/sessions/router.py  → SessionService → SessionRepository
   │                                            │
   ▼                                            ▼
schemas (Pydantic response)           db/models/message.py (SQLAlchemy)
```

---

## The composition root (the unblock)

Currently `Pipeline.__init__` hardcodes `SileroVADEngine`, `SpeechToText`,
`LLMEngine`, `TextToSpeech` *inside* itself — adding a backend means editing
the orchestrator. After the refactor:

```python
# core/container.py
def build_container(settings: AppConfig) -> VoiceContainer:
    return VoiceContainer(
        vad_factory=lambda: build_vad(settings.vad),      # registry.py: cfg.vad.backend="silero" → SileroVAD
        stt_factory=lambda: build_stt(settings.stt),     # config-driven
        llm_factory=lambda: build_llm(settings.llm),
        tts_factory=lambda: build_tts(settings.tts),
        db=async_engine(settings.db_url),
    )

# domains/sessions/handler.py
class SessionHandler:
    def __init__(self, container: VoiceContainer, user: User, session_id: str, ...):
        self._pipeline = Pipeline(
            vad=container.vad_factory(),     # fresh per-WS state, nothing shared
            stt=container.stt_factory(),
            llm=container.llm_factory(),
            tts=container.tts_factory(),
            conversation=ConversationService(container.db, user.id),
            echo=EchoCanceller(settings.echo),
            filter=HallucinationFilter(settings.filter),
            ...
        )
```

Add Deepgram STT later → one entry in `registry.py` + `cfg.stt.backend="deepgram"`.
**No `pipeline.py` edit.**

---

## DB schema

```sql
-- users
users
  id           serial PK
  uuid         uuid unique
  email        text unique
  created_at   timestamptz
  last_login   timestamptz
  deleted_at   timestamptz              -- soft delete

-- sessions
sessions
  id           serial PK
  uuid         uuid unique
  user_id      int FK → users.id
  status       enum (active/disconnected/closed)
  last_seen_at timestamptz
  created_at   timestamptz
  closed_at    timestamptz
  deleted_at   timestamptz

-- messages
messages
  id           serial PK
  uuid         uuid unique
  session_id   int FK → sessions.id
  role         enum (user/assistant)
  content      text
  confidence   float
  latency_ms   float
  created_at   timestamptz
  deleted_at   timestamptz
```

---

## Phased sequence

Each phase is a standalone, green-test commit.

### Phase 0 — Scaffolding (no behavior change)

- Create `app/` package tree as above.
- Add `docker-compose.yml` (postgres:16 + app service), `.env.example`, `alembic.ini`.
- Add `app/core/config.py` using `pydantic-settings` `BaseSettings` reading env,
  building the existing frozen `AppConfig` dataclasses as the output.
  Remove the hardcoded `lm-studio-api-key` default → `SecretStr` required.
- Add `app/__main__.py` as the new entry point (`python -m app`).

### Phase 1 — DB layer

- `app/db/database.py` async engine (asyncpg) + `get_db` async dependency.
- `app/db/models/base_models.py` + `user.py` + `session.py` + `message.py`.
- `app/db/config.py` soft-delete filter (with_loader_criteria).
- `app/db/migrations/` alembic env.py mirroring psm-backend pattern.
- First migration creates tables. No app code uses them yet.

### Phase 2 — Engine refactor (the unblock)

- Rename Protocols: `VADBackend/STTBackend/LLMBackend/TTSBackend`.
- Rename concretes: `SileroVAD`, `FasterWhisperSTT`, `OpenAILLM`, `Qwen3TTS`.
- Rename files: `voice_activity_detection.py`, `speech_to_text.py`, `openai_llm.py`, `text_to_speech.py`.
- Add `engine/registry.py`: `build_vad(cfg)`, `build_stt(cfg)`, `build_llm(cfg)`, `build_tts(cfg)`.
- `Pipeline.__init__` now takes injected backends (signature change).
- Lazy CUDA-import-on-construct moves into `build_vad`.
- Fix `test_llm.py` + `test_stt.py` in the same commit.

### Phase 3 — domains/sessions + WS extraction

- Move WS endpoint out of `main.py` into `domains/sessions/router.py`.
- `SessionService` now DB-backed, keeps in-memory grace pool as hot state only.
- `SessionConflictError` → mapped by exception handler to HTTP 409.
- `SessionHandler` receives backends from `VoiceContainer` via constructor.

### Phase 4 — Conversations persistence + EventBus

- `domains/conversations/` — `ConversationService` persists turns to `messages`
  table via fire-and-forget bounded `asyncio.Queue`.
- `pipeline.py` emits `StageEvent`s on `EventBus`.
  Subscribers = WS sender, persistence, metrics, debug logger.
- `models.py` migrates to `domains/sessions/schema.py`.

### Phase 5 — REST surface + auth + health

- `domains/auth/router.py` — login/me/logout + `POST /api/v1/voice-token`.
- `domains/sessions/router.py` REST: `POST/GET/DELETE /api/v1/sessions`,
  `GET /api/v1/sessions/{id}/messages`.
- `domains/health/router.py` — `/api/health`, `/api/readyz`, `/api/services`.
- `api/routes.py` public_router + private_router (guarded by `Depends(verify_token)`).
- `main.py` shrinks to ~30 lines; CORS lockdown, Sentry, exception handlers.

### Phase 6 — Observability + cleanup

- Structured logging (structlog), Sentry integration.
- OpenAPI cleanup (strip 422s, common error responses).
- Update `README.md` + `CHANGELOG.md` + `AGENTS.md`.

---

## Key invariants preserved (AGENTS.md)

- One `Pipeline` per WS — `build_vad()` called fresh per `SessionHandler`, state never shared.
- `registry.py` keeps the lazy concrete import CUDA-safe (VAD built inside
  `build_vad`, not at module import).
- Single VAD/TTS backend — `registry.py` has one entry each; no dual-backend logic.
- `SessionConflictError` preserved as a typed conflict path.
- "Reconnect by session_id alone" hijack risk fixed at Phase 5 (WS handshake
  token bound to `user_uuid`).
- No global mutable state across WebSocket connections.
