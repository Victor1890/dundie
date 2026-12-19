---
status: accepted
---

# Make the backend stateless, with one module per feature

The backend keeps no data. It drops the database, the ORM, `POST /sessions` and `SessionManager`, and the server generates the call id and sends it in `session_ready`. Nothing ever read the stored rows, and the relay already enforces one call at a time. Layer folders (`domains/`, `core/`, `common/`, `api/`) give way to feature modules, so a reader finds a feature in one place.

## Target layout

```
backend/app/
├── main.py       app, lifespan, CORS, router wiring
├── config.py     frozen dataclass config, only what remains
├── health/       GET /health
└── call/
    ├── router.py       WS /ws/transcriptions, one-call lock
    ├── relay.py        DuplexRelay, UtteranceTracker, probe_model_server
    ├── transcript.py   learner transcript (faster-whisper on CPU)
    ├── limits.py       time and silence limits
    └── messages.py     WebSocket Pydantic models and ErrorCode
backend/tests/          flat, files renamed to match the modules
```

## Decisions

- No database, ORM, migrations or `DB_PATH`. If call history comes back, it is a new decision.
- No `POST /sessions`. The browser opens the WebSocket directly.
- Grammar Lab is removed from the backend (`llm`, `grammar`, `conversation`, config, prompt). Git history keeps it.
- `common/` goes. FastAPI's default error shape replaces the `{"error": {...}}` envelope, unless the frontend parses it.
- Only `GET /health` and the WebSocket remain. `/api/version` and the `/api` prefix go.
- `pyjwt`, `bcrypt` and `pydantic[email]` are removed. `python-dotenv` is removed if config works without it.

## Considered Options

- Keep SQLite for call history: nothing reads it, so it is cost without a use.
- Keep layer folders: a two-feature backend does not need four layers.

## Consequences

- Transcripts exist only in the browser. A closed call leaves nothing on the server.
- The frontend changes: it stops calling `POST /api/sessions` and reads `session_id` from `session_ready`.
- The `AGENTS.md` conventions about `responses=` on every endpoint and the error envelope are retired.
