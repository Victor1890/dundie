# AGENTS.md

Context for AI coding agents working in `backend/`. Verify against the code: this project has a history of docs drifting from reality.

## Project overview

`dundie-backend` is a self-hosted real-time voice backend, not a library. The call runs on the **PersonaPlex** model server (full duplex; patched moshi.cpp with CUDA on Linux, personaplex-mlx on Apple Silicon). The backend is a relay:

browser mic → WebSocket `/ws/transcriptions` → `DuplexRelay` → model server (:4100) → Eimy's audio and words back to the browser.

Design: `docs/specs/personaplex-integration.md`, `docs/adr/0001-personaplex-through-patched-moshi-cpp.md` and, for macOS, `docs/adr/0003-mlx-model-server-on-apple-silicon.md` (proposed).

`HF_TOKEN` is optional on Linux and macOS: `setup-duplex.sh` sends it on curl stdin through `hf_curl` when set. macOS setup needs `uv`, no token (weights default to the ungated mirror `kp-forks/personaplex-7b-v1`; `PERSONAPLEX_WEIGHTS_REPO` plus `HF_TOKEN` selects the gated official repo), and about 17 GB of disk. A remote model server is reached through `DUPLEX_HOST`.

The three scripts load `backend/.env` through `scripts/load-env.sh` (parsed, never sourced; the shell environment wins; `DUNDIE_ENV_FILE` overrides the path). NEVER read `.env`; key names live in `.env.example`.

The old VAD → STT → LLM → TTS pipeline (Silero, faster-qwen3-tts, echo canceller, hallucination filter, `pipeline.py`) is removed. Do not bring it back. The backend installs no PyTorch, TorchAudio, Transformers or ONNX Runtime.

**Design:** `docs/adr/0002-stateless-feature-module-backend.md`. The backend is stateless, with one module per feature. Do not add a database, an ORM or a layer folder.

## Setup & commands

```bash
scripts/setup.sh         # venv and Python dependencies via uv
scripts/setup-duplex.sh    # Linux: patched moshi.cpp + models; macOS: pinned personaplex-mlx venv + weights (ungated mirror; HF_TOKEN only for the gated repo) into backend/duplex/.cache/dundie-duplex (or $DUPLEX_HOME)
scripts/run-duplex.sh      # model server on 127.0.0.1:4100 (Linux: CUDA; macOS: MLX)
python -m app              # backend on :4000, from backend/
uv run pytest              # hermetic: a fake model server stands in for PersonaPlex
ruff check . && ruff format .
mypy app
```

## Repo layout

```
backend/app/
├── main.py                  FastAPI app, lifespan, CORS, router wiring
├── config.py                frozen dataclass config tree (AppConfig root)
├── health/router.py         GET /health
├── call/
│   ├── router.py            WS /ws/transcriptions, one-call lock
│   ├── relay.py             DuplexRelay, UtteranceTracker, probe_model_server
│   ├── transcript.py        learner transcript: volume utterances, faster-whisper on CPU
│   ├── limits.py            time and silence limits with warnings
│   └── messages.py          Pydantic WebSocket message models + ErrorCode
└── prompts/                 teachers/eimy-duplex.txt
backend/duplex/              patches and C++ model server source
backend/duplex/mlx/          macOS model server: server.py, patches/
backend/scripts/             setup.sh, setup-duplex.sh, run-duplex.sh, release.py
```

## Architecture notes

- One call at a time. `_call_active` in `router.py` and the model server both enforce it. A second connection gets `error` with `busy`.
- `/health` never imports PyTorch. It reports the model server as `up`, `busy` or `down`.
- The backend is stateless: no database, no `POST /sessions`. The WebSocket generates the `session_id`.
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

If you change behavior that is documented, update `README.md`, `backend/README.md` and this file in the same change. `CHANGELOG.md`, `TODO.md` and `diagnostic.md` are historical and describe the removed pipeline.
