# Dundie Backend

Real-time voice backend for Eimy, the English teacher. The browser streams microphone audio over a WebSocket. The backend relays it to the **PersonaPlex** model server ([`server-duplex/`](../server-duplex/README.md), full duplex) and relays Eimy's audio and words back. A CPU faster-whisper pass writes down the learner's words and sends them to the browser. Nothing is saved.

```
Browser mic ──float32 PCM @24kHz──▶  WebSocket (:4000)  ──▶  relay  ──▶  model server (:4100)
   ▲                                                                            │
   └──────────── Eimy's audio (binary) + JSON control messages ◀────────────────┘
```

Design: [`docs/specs/personaplex-integration.md`](../docs/specs/personaplex-integration.md) and [ADR 0004](../docs/adr/0004-rust-model-server-on-linux.md).

## Features

- **Full duplex.** Eimy hears and speaks at the same time and stops when interrupted.
- **One call at a time.** The model server holds one call. A second connection gets an `error` with `busy`.
- **Learner transcript.** faster-whisper `small.en` on CPU cuts the learner's audio into utterances and sends their text. The model downloads on the first utterance.
- **Silence limit.** A call without learner speech gets a warning one minute early, then ends.
- **Health.** `GET /health` reports the model server as `up`, `busy` or `down`.

## Quick start

Set up and start the model server first: [`server-duplex/README.md`](../server-duplex/README.md).

```bash
# from the backend/ directory
uv sync --python 3.10         # venv and Python dependencies (no PyTorch)
uv run app                    # backend on http://0.0.0.0:4000
```

In Docker: [Run with Docker](../README.md#run-with-docker).

- The image runs `uv run --no-sync app`. The packages are installed when it is built.
- Port 4000 is not published. Only the other containers reach it.
- The transcript model stays in the `whisper` volume.
- The container is healthy only when `/health` says `ok`, so the model server must answer too.

## Call flow

1. The client opens `ws://localhost:4000/ws/transcriptions`, or the same path on the frontend's address in Docker. The backend generates the `session_id`.
2. The backend connects to the model server. If it is busy, the client gets `error` (`busy`).
3. The backend sends `session_ready` with the `session_id` once the model is ready (a few seconds).
4. The client sends binary frames: `float32` PCM, 24 kHz, mono. Audio sent before `session_ready` waits and then arrives late. The backend sends Eimy's audio as binary frames and everything else as JSON.

### Server to client messages

| `type`                 | Fields                                               | When                                |
| ---------------------- | ---------------------------------------------------- | ----------------------------------- |
| `session_ready`        | `session_id`, `latency_ms`                           | The model is ready                  |
| `speaking`             | `speaking`                                           | Eimy starts or stops talking        |
| `assistant_text`       | `text`                                               | A piece of Eimy's words             |
| `full_response`        | `text`, `latency_ms`                                 | Eimy finished an utterance          |
| `full_transcription`   | `text`, `confidence`, `latency_ms`                   | A learner utterance was transcribed |
| `call_warning`         | `seconds_left`                                       | The silence limit is a minute away  |
| `call_warning_cleared` |                                                      | The learner spoke again             |
| `call_ended`           |                                                      | The silence limit ended the call    |
| `overloaded`           | `latency_ms`                                         | The relay dropped audio under load  |
| `error`                | `code`, `message`, `retryable`, `latency_ms`         | `busy`, model server error          |

The models live in [`app/call/messages.py`](app/call/messages.py). The relay only sends the `internal_error` code.

### Inside a call

| Part | What it does |
| --- | --- |
| `DuplexRelay` | Cuts browser audio into 80 ms frames and sends one every 80 ms, or silence when none is ready |
| Input buffer | Holds 400 ms. Older audio is dropped and the browser gets `overloaded` |
| `UtteranceTracker` | Sends `speaking` from Eimy's loudness, and `full_response` after 1 s without new words |
| `LearnerTranscript` | An utterance ends after 0.7 s of quiet or at 20 s. One transcription runs and one waits |
| `SilenceLimit` | Only the learner's speech resets the silence limit |

- Eimy's prompt: [`app/prompts/teachers/eimy-duplex.txt`](app/prompts/teachers/eimy-duplex.txt).
- The relay tries to connect 5 times, then waits up to 30 s for the model server to get ready.
- The model server cannot stop while it loads. A call that starts after a cancelled one waits for that load to finish.

## Endpoints

| Method | Path                 | Description                                                    |
| ------ | -------------------- | -------------------------------------------------------------- |
| `GET`  | `/health`            | `{"status": "ok", "model_server": "up"}`; `busy` during a call |
| `WS`   | `/ws/transcriptions` | The call (optional `?session_id=`)                             |

## Configuration

Frozen dataclasses in [`app/config.py`](app/config.py). `get_config()` reads environment variables (dotenv files work). In Docker, set them under `environment` in `compose.yaml`, for Linux and Mac.

| Group              | Settings                                                                       |
| ------------------ | ------------------------------------------------------------------------------ |
| `AppConfig`        | `HOST` (`0.0.0.0`), `PORT` (`4000`)                                            |
| `DuplexConfig`     | `DUPLEX_PROMPT_FILE`; host, port and voice: [`server-duplex/README.md`](../server-duplex/README.md) |
| `CallLimitsConfig` | `CALL_SILENCE_LIMIT_S` (`180`), `warn_s` (`60`)                                |

## Layout

```
backend/
├── Dockerfile
├── app/
│   ├── main.py               FastAPI app, router wiring
│   ├── config.py             frozen config tree
│   ├── health/               GET /health
│   ├── call/
│   │   ├── router.py         WS /ws/transcriptions, one-call lock
│   │   ├── relay.py          relay to the model server, utterance tracker
│   │   ├── transcript.py     learner transcript (faster-whisper, CPU)
│   │   ├── limits.py         silence limit
│   │   └── messages.py       WebSocket message models
│   └── prompts/              eimy-duplex.txt
└── tests/                    unit tests, mocked, no GPU
```

## Development

```bash
uv run pytest                 # hermetic: a fake model server stands in for PersonaPlex
uv run ruff check . && uv run ruff format .
uv run mypy app
```

See [`AGENTS.md`](AGENTS.md).

## Known limits

- Any website can open a call: the WebSocket does not check the `Origin` header.
- No rate limiting on new WebSocket connections and no maximum frame size on incoming audio.
- The model remembers about 60 seconds of the call.
