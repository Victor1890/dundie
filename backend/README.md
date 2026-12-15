# Dundie Backend

Real-time voice backend for Emma, the English teacher. The browser streams microphone audio over a WebSocket. The backend relays it to the **PersonaPlex** model server (a patched moshi.cpp, full duplex) and relays Emma's audio and words back. A CPU faster-whisper pass writes the learner's words to the saved history.

```
Browser mic ──float32 PCM @24kHz──▶  WebSocket (:4000)  ──▶  relay  ──▶  model server (:4100)
   ▲                                                                            │
   └──────────── Emma's audio (binary) + JSON control messages ◀────────────────┘
```

Design: [`docs/specs/personaplex-integration.md`](../docs/specs/personaplex-integration.md) and [ADR 0001](../docs/adr/0001-personaplex-through-patched-moshi-cpp.md).

## Features

- **Full duplex.** Emma hears and speaks at the same time and stops when interrupted.
- **One call at a time.** The model server holds one call. A second connection gets an `error` with `busy`.
- **Learner transcript.** faster-whisper `small.en` on CPU cuts the learner's audio into utterances and saves them.
- **Call limits.** A time limit and a silence limit warn one minute early and end the call with a reason.
- **Microphone warnings.** Clipping and a muted microphone are reported to the client.
- **Grammar Lab.** Off by default. Set `GRAMMAR_ENABLED=true` and an OpenAI-compatible LLM to turn it on.
- **Health.** `GET /health` reports the model server as `up`, `busy` or `down`.

## Quick start

Needs an NVIDIA GPU, `nvcc` and `cmake` for the model server.

```bash
# from the backend/ directory
./setup.sh                    # venv and Python dependencies (no PyTorch)
source .venv/bin/activate
scripts/setup-duplex.sh       # builds the patched model server, downloads models
scripts/run-duplex.sh         # model server on 127.0.0.1:4100

python -m app                 # backend on http://0.0.0.0:4000 (another terminal)
```

## Call flow

1. `POST /api/sessions` creates a session and returns `session_id`.
2. The client opens `ws://localhost:4000/ws/transcriptions?session_id=<id>`.
3. The backend connects to the model server. If it is busy, the client gets `error` (`busy`).
4. The backend sends `session_ready` once the model is ready (about 5 to 6 s).
5. The client sends binary frames: `float32` PCM, 24 kHz, mono. The backend sends Emma's audio as binary frames and everything else as JSON.

### Server to client messages

| `type`                 | Fields                                               | When                                |
| ---------------------- | ---------------------------------------------------- | ----------------------------------- |
| `session_ready`        | `session_id`, `latency_ms`                           | The model is ready                  |
| `speaking`             | `speaking`                                           | Emma starts or stops talking        |
| `assistant_text`       | `text`                                               | A piece of Emma's words             |
| `full_response`        | `text`, `latency_ms`                                 | Emma finished an utterance          |
| `full_transcription`   | `text`, `confidence`, `latency_ms`                   | A learner utterance was transcribed |
| `grammar_insight`      | `original`, `corrected`, `suggestions`, `latency_ms` | Grammar Lab result (when enabled)   |
| `call_warning`         | `reason`, `seconds_left`                             | A limit is one minute away          |
| `call_warning_cleared` |                                                      | The learner spoke again             |
| `call_ended`           | `reason`                                             | A limit ended the call              |
| `overloaded`           | `latency_ms`                                         | The relay dropped audio under load  |
| `error`                | `code`, `message`, `retryable`, `latency_ms`         | `busy`, model server error          |

The models live in [`app/models.py`](app/models.py). The relay only sends the `internal_error` code.

## REST endpoints

| Method | Path                 | Description                                                    |
| ------ | -------------------- | -------------------------------------------------------------- |
| `GET`  | `/health`            | `{"status": "ok", "model_server": "up"}`; `busy` during a call |
| `GET`  | `/api/version`       | `{"version": "0.1.0"}`                                         |
| `POST` | `/api/sessions`      | Create a session                                               |
| `WS`   | `/ws/transcriptions` | The call (`?session_id=`)                                      |

## Configuration

Frozen dataclasses in [`app/config.py`](app/config.py). `get_config()` reads environment variables (dotenv files work).

| Group              | Settings                                                                       |
| ------------------ | ------------------------------------------------------------------------------ |
| `AppConfig`        | `HOST` (`0.0.0.0`), `PORT` (`4000`), `CORS_ORIGINS`, `DB_PATH`                 |
| `DuplexConfig`     | `DUPLEX_HOST` (`127.0.0.1`), `DUPLEX_PORT` (`4100`), `DUPLEX_VOICE`, `DUPLEX_PROMPT_FILE` |
| `CallLimitsConfig` | `CALL_TIME_LIMIT_S` (`900`), `CALL_SILENCE_LIMIT_S` (`180`), `warn_s` (`60`)   |
| `LLMConfig`        | `LLM_BASE_URL`, `LLM_MODEL_ID`, `LLM_API_KEY` (Grammar Lab only)               |
| `GrammarConfig`    | `GRAMMAR_ENABLED` (`false`), `GRAMMAR_MODEL_ID`                                |

## Layout

```
backend/
├── setup.sh                  venv and Python dependencies
├── scripts/                  setup-duplex.sh, run-duplex.sh, release.py
├── duplex/                   patches and the model server source (C++)
├── app/
│   ├── main.py               FastAPI app, lifespan, /health
│   ├── config.py             frozen config tree
│   ├── models.py             WebSocket message models
│   ├── common/               error handlers, OpenAPI, responses
│   ├── db/                   SQLAlchemy engine and models
│   ├── domains/session/      router (REST + WS relay), service, manager, repository
│   ├── core/
│   │   ├── duplex.py         relay to the model server, utterance tracker
│   │   ├── transcript.py     learner transcript (faster-whisper, CPU)
│   │   ├── call_limits.py    time and silence limits
│   │   └── llm.py, grammar.py, conversation.py    Grammar Lab
│   └── prompts/              emma-duplex.txt, grammar/analyze.txt
└── tests/                    unit tests, mocked, no GPU
```

## Development

```bash
uv sync --extra dev
pytest                        # hermetic: a fake model server stands in for PersonaPlex
ruff check . && ruff format .
mypy app
```

See [`CONTRIBUTING.md`](CONTRIBUTING.md) and [`AGENTS.md`](AGENTS.md).

## Known limits

- CORS is wide open (`allow_origins=["*"]` with credentials). Lock it down before production.
- No rate limiting on new WebSocket connections and no maximum frame size on incoming audio.
- The model remembers about 60 seconds of the call.
