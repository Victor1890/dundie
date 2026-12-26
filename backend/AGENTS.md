# AGENTS.md

Context for AI coding agents working in `backend/`. Verify against the code: this project has a history of docs drifting from reality.

## Project overview

`dundie-backend` is a self-hosted real-time voice backend, not a library. The call runs on the **PersonaPlex** model server (full duplex), which lives in `server-duplex/`. The backend is a relay:

browser mic → WebSocket `/ws/transcriptions` → `DuplexRelay` → model server (:4100) → Eimy's audio and words back to the browser.

Design: `docs/specs/personaplex-integration.md`, `docs/adr/0001-personaplex-through-patched-moshi-cpp.md` and `docs/adr/0004-rust-model-server-on-linux.md`.

Model server rules: root `AGENTS.md`. Its setup, models, protocol and the env/port/voice contract: `server-duplex/README.md`.

NEVER read `.env`; key names live in `.env.example`.

The old VAD → STT → LLM → TTS pipeline (Silero, faster-qwen3-tts, echo canceller, hallucination filter, `pipeline.py`) is removed. Do not bring it back. The backend installs no PyTorch, TorchAudio, Transformers or ONNX Runtime.

**Design:** `docs/adr/0002-stateless-feature-module-backend.md`. The backend is stateless, with one module per feature. Do not add a database, an ORM or a layer folder.

## Setup & commands

```bash
scripts/setup.sh         # venv and Python dependencies via uv
uv run app                 # backend on :4000, from backend/
uv run pytest              # hermetic: a fake model server stands in for PersonaPlex
uv run ruff check . && uv run ruff format .
uv run mypy app
```

## Architecture notes

- One call at a time. `_call_active` in `router.py` and the model server both enforce it. A second connection gets `error` with `busy`.
- `/health` never imports PyTorch. It reports the model server as `up`, `busy` or `down`.
- The backend is stateless: no database, no `POST /sessions`. The WebSocket generates the `session_id`.
- `messages.py` still defines `partial_transcription`, `chunk_response`, `interrupted` and four error codes from the old pipeline. Nothing sends them.
- `AudioConfig` and `CORS_ORIGINS` are in the config, but nothing uses them.
- The learner transcript is a separate CPU path (`call/transcript.py`). It never blocks the audio relay.
- `pyproject.toml` overrides `onnxruntime` with an impossible marker: faster-whisper lists it only for a VAD filter that the transcript never uses. Do not remove the override, and do not turn on `vad_filter`.

## Conventions

- Type hints everywhere. `logging`, never `print()`.
- Frozen dataclasses for config; do not make config mutable.
- Every WebSocket message goes through a Pydantic model in `call/messages.py`, never a raw dict. A new message type gets a model in the same change.
- REST errors use FastAPI defaults (`{"detail": ...}`). There is no custom error envelope.
- `pyproject.toml` inline tables use `=`, not `:` (`package-dir = {"" = "app"}`).
- Grep the whole repo, including `tests/`, for every call site before finishing a signature change.
- Unrelated cleanup goes in its own commit.

## Tests

All tests are hermetic: no GPU, no model server, no live LLM. `test_relay.py` uses a fake model server. Keep them fast.

## Known gaps

- CORS is `allow_origins=["*"]` with credentials. Lock it down before production.
- No rate limiting on new WebSocket connections and no maximum incoming frame size.
- The model remembers about 60 seconds of the call.

## Documentation hygiene

If you change behavior that is documented, update `README.md`, `backend/README.md` and this file in the same change. `CHANGELOG.md` is historical and describes the removed pipeline.
