# Dundie Backend

Real-time voice backend for Eimy, the English teacher. The browser streams microphone audio over a WebSocket. The backend relays it to the **PersonaPlex** model server (a patched moshi.cpp, full duplex) and relays Eimy's audio and words back. A CPU faster-whisper pass writes the learner's words to the saved history.

```
Browser mic ──float32 PCM @24kHz──▶  WebSocket (:4000)  ──▶  relay  ──▶  model server (:4100)
   ▲                                                                            │
   └──────────── Eimy's audio (binary) + JSON control messages ◀────────────────┘
```

Design: [`docs/specs/personaplex-integration.md`](../docs/specs/personaplex-integration.md) and [ADR 0001](../docs/adr/0001-personaplex-through-patched-moshi-cpp.md).

## Features

- **Full duplex.** Eimy hears and speaks at the same time and stops when interrupted.
- **One call at a time.** The model server holds one call. A second connection gets an `error` with `busy`.
- **Learner transcript.** faster-whisper `small.en` on CPU cuts the learner's audio into utterances and saves them.
- **Call limits.** A time limit and a silence limit warn one minute early and end the call with a reason.
- **Microphone warnings.** Clipping and a muted microphone are reported to the client.
- **Health.** `GET /health` reports the model server as `up`, `busy` or `down`.

## Quick start

The model server needs one of:

- Linux with an NVIDIA GPU, `nvcc` and `cmake`. Setup downloads pinned GGUF model files. `HF_TOKEN` is optional.
- An Apple Silicon Mac with `uv`. Setup builds a Python 3.12 venv with the pinned personaplex-mlx and downloads about 17 GB of weights. Weights come from the ungated mirror `kp-forks/personaplex-7b-v1`. For the official gated `nvidia/personaplex-7b-v1`, set `PERSONAPLEX_WEIGHTS_REPO` to it and export `HF_TOKEN`.

`HF_TOKEN` is read by `setup-duplex.sh` on Linux and macOS. It is optional (it helps with rate limits) except for the gated repo. The script sends it on curl's stdin, never in an argument.

`setup.sh`, `setup-duplex.sh` and `run-duplex.sh` also read `backend/.env` (copy `.env.example`), so you can put `HF_TOKEN` there instead of exporting it. A variable already set in your shell wins over the file. The files are parsed, not sourced: values are never executed.

No Mac or GPU? Run the model server on a Linux NVIDIA box and point `DUPLEX_HOST` at it.

```bash
# from the backend/ directory
scripts/setup.sh              # venv and Python dependencies (no PyTorch)
source .venv/bin/activate
scripts/setup-duplex.sh       # Linux: builds the patched model server, downloads models; Mac: MLX venv and weights
scripts/run-duplex.sh         # model server on 127.0.0.1:4100 (CUDA on Linux, MLX on Mac)

python -m app                 # backend on http://0.0.0.0:4000 (another terminal)
```

## Call flow

1. The client opens `ws://localhost:4000/ws/transcriptions`. The backend generates the `session_id`.
2. The backend connects to the model server. If it is busy, the client gets `error` (`busy`).
3. The backend sends `session_ready` with the `session_id` once the model is ready (about 5 to 6 s).
4. The client sends binary frames: `float32` PCM, 24 kHz, mono. The backend sends Eimy's audio as binary frames and everything else as JSON.

### Server to client messages

| `type`                 | Fields                                               | When                                |
| ---------------------- | ---------------------------------------------------- | ----------------------------------- |
| `session_ready`        | `session_id`, `latency_ms`                           | The model is ready                  |
| `speaking`             | `speaking`                                           | Eimy starts or stops talking        |
| `assistant_text`       | `text`                                               | A piece of Eimy's words             |
| `full_response`        | `text`, `latency_ms`                                 | Eimy finished an utterance          |
| `full_transcription`   | `text`, `confidence`, `latency_ms`                   | A learner utterance was transcribed |
| `call_warning`         | `reason`, `seconds_left`                             | A limit is one minute away          |
| `call_warning_cleared` |                                                      | The learner spoke again             |
| `call_ended`           | `reason`                                             | A limit ended the call              |
| `overloaded`           | `latency_ms`                                         | The relay dropped audio under load  |
| `error`                | `code`, `message`, `retryable`, `latency_ms`         | `busy`, model server error          |

The models live in [`app/call/messages.py`](app/call/messages.py). The relay only sends the `internal_error` code.

## REST endpoints

| Method | Path                 | Description                                                    |
| ------ | -------------------- | -------------------------------------------------------------- |
| `GET`  | `/health`            | `{"status": "ok", "model_server": "up"}`; `busy` during a call |
| `WS`   | `/ws/transcriptions` | The call (optional `?session_id=`)                             |

## Configuration

Frozen dataclasses in [`app/config.py`](app/config.py). `get_config()` reads environment variables (dotenv files work).

| Group              | Settings                                                                       |
| ------------------ | ------------------------------------------------------------------------------ |
| `AppConfig`        | `HOST` (`0.0.0.0`), `PORT` (`4000`), `CORS_ORIGINS`                            |
| `DuplexConfig`     | `DUPLEX_HOST` (`127.0.0.1`), `DUPLEX_PORT` (`4100`), `DUPLEX_VOICE`, `DUPLEX_PROMPT_FILE` |
| `CallLimitsConfig` | `CALL_TIME_LIMIT_S` (`900`), `CALL_SILENCE_LIMIT_S` (`180`), `warn_s` (`60`)   |

## Layout

```
backend/
├── scripts/                  setup.sh, setup-duplex.sh, run-duplex.sh, release.py
├── duplex/                   patches and the model server source (C++)
│   └── mlx/                  macOS model server (server.py) and patches
├── app/
│   ├── main.py               FastAPI app, lifespan, router wiring
│   ├── config.py             frozen config tree
│   ├── health/               GET /health
│   ├── call/
│   │   ├── router.py         WS /ws/transcriptions, one-call lock
│   │   ├── relay.py          relay to the model server, utterance tracker
│   │   ├── transcript.py     learner transcript (faster-whisper, CPU)
│   │   ├── limits.py         time and silence limits
│   │   └── messages.py       WebSocket message models
│   └── prompts/              eimy-duplex.txt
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
