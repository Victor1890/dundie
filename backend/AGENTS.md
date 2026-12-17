# AGENTS.md

Context for AI coding agents working in `backend/`. Verify against the code: this project has a history of docs drifting from reality.

## Project overview

`dundie-backend` is a self-hosted real-time voice backend, not a library. The call runs on the **PersonaPlex** model server (patched moshi.cpp, full duplex, local GPU). The backend is a relay:

browser mic → WebSocket `/ws/transcriptions` → `DuplexRelay` → model server (:4100) → Emma's audio and words back to the browser.

Design: `docs/specs/personaplex-integration.md` and `docs/adr/0001-personaplex-through-patched-moshi-cpp.md`.

The old VAD → STT → LLM → TTS pipeline (Silero, faster-qwen3-tts, echo canceller, hallucination filter, `pipeline.py`) is removed. Do not bring it back. The backend installs no PyTorch, TorchAudio, Transformers or ONNX Runtime.

**Target design:** `docs/adr/0002-stateless-feature-module-backend.md`. The backend is moving to a stateless layout with one module per feature. The layout below is the current state until that work lands. Do not add a database, an ORM or a layer folder.

## Setup & commands

```bash
./setup.sh                 # venv and Python dependencies via uv
scripts/setup-duplex.sh    # patched moshi.cpp + models into ~/.cache/dundie-duplex (or $DUPLEX_HOME)
scripts/run-duplex.sh      # model server on 127.0.0.1:4100
python -m app              # backend on :4000, from backend/
uv run pytest              # hermetic: a fake model server stands in for PersonaPlex
ruff check . && ruff format .
mypy app
```

## Repo layout

```
backend/app/
├── main.py                  FastAPI app, lifespan, /health, /api/version
├── config.py                frozen dataclass config tree (AppConfig root)
├── models.py                Pydantic WebSocket message models + ErrorCode
├── common/                  exception handlers, OpenAPI, swagger responses, base schemas
├── db/                      async SQLAlchemy engine and models (Session, Message)
├── domains/session/
│   ├── router.py            POST /sessions + WS /ws/transcriptions (the relay)
│   ├── service.py           create_session, get_session_manager() lazy singleton
│   ├── manager.py           SessionManager: metadata between POST and WS connect
│   └── repository.py        create_db_session, save_message, close_db_session
├── core/
│   ├── duplex.py            DuplexRelay, UtteranceTracker, probe_model_server
│   ├── transcript.py        learner transcript: volume utterances, faster-whisper on CPU
│   ├── call_limits.py       time and silence limits with warnings
│   ├── llm.py               OpenAI-compatible streaming client (Grammar Lab)
│   ├── grammar.py           GrammarAnalyzer (Grammar Lab)
│   └── conversation.py      turn history used by llm.py
└── prompts/                 teachers/emma-duplex.txt, grammar/analyze.txt
backend/duplex/              patches and C++ model server source
backend/scripts/             setup-duplex.sh, run-duplex.sh, release.py
```

## Architecture notes

- One call at a time. `_call_active` in `router.py` and the model server both enforce it. A second connection gets `error` with `busy`.
- `/health` never imports PyTorch. It reports the model server as `up`, `busy` or `down`.
- `SessionManager` only holds the metadata that `POST /sessions` stores until the WebSocket pops it. It builds nothing.
- The learner transcript is a separate CPU path (`core/transcript.py`). It never blocks the audio relay.
- Grammar Lab is off by default (`GRAMMAR_ENABLED`). `core/llm.py` and `core/grammar.py` stay for it.
- `pyproject.toml` overrides `onnxruntime` with an impossible marker: faster-whisper lists it only for a VAD filter that the transcript never uses. Do not remove the override, and do not turn on `vad_filter`.

## Conventions

- Type hints everywhere. `logging`, never `print()`.
- Frozen dataclasses for config; do not make config mutable.
- Every WebSocket message goes through a Pydantic model in `models.py`, never a raw dict. A new message type gets a model in the same change.
- Every REST endpoint has `responses=`, `summary=`, `description=` (see `common/swagger/responses.py`).
- Errors follow `{"error": {"code", "message", "details"}}` through the global handlers in `common/exceptions/handlers.py`.
- `pyproject.toml` inline tables use `=`, not `:` (`package-dir = {"" = "app"}`).
- Grep the whole repo, including `tests/`, for every call site before finishing a signature change.
- Unrelated cleanup goes in its own commit.

## Tests

All tests are hermetic: no GPU, no model server, no live LLM. `test_duplex_relay.py` uses a fake model server. Keep them fast.

## Known gaps

- CORS is `allow_origins=["*"]` with credentials. Lock it down before production.
- No rate limiting on new WebSocket connections and no maximum incoming frame size.
- The model remembers about 60 seconds of the call.

## Documentation hygiene

If you change behavior that is documented, update `README.md`, `backend/README.md` and this file in the same change. `CHANGELOG.md`, `TODO.md` and `diagnostic.md` are historical and describe the removed pipeline.
