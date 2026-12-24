<!--
Dundie — Real-time AI English-teacher voice assistant
https://github.com/Victor1890/dundie
-->

<div align="center">

# Dundie

### Real-time AI English-teacher voice assistant

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10+-blue.svg)](https://www.python.org/)
[![Node 22+](https://img.shields.io/badge/Node-22+-green.svg)](https://nodejs.org/)
[![React 19](https://img.shields.io/badge/React-19-61dafb.svg)](https://react.dev/)
[![Status: Prototype](https://img.shields.io/badge/status-prototype-orange.svg)]()

[Frontend](frontend/) | [Backend](backend/) | [Design System](frontend/docs/design-system-guide.md) | [Contributing](#contributing)

</div>

---

Dundie is a real-time voice assistant for learning English. You speak naturally to **Eimy** — an AI teacher persona — and it transcribes, replies in conversation, corrects your English mid-flow, and talks back. A browser client over WebSocket, a Python relay server in front of the PersonaPlex model server, full duplex end to end.

```
Browser mic ──AudioWorklet──▶  WebSocket  ──▶  relay  ──▶  PersonaPlex model server (:4100)
     ▲                                                              │
     └──────── Eimy's audio + JSON control (words, warnings) ◀──────┘
```

## Features

- **Full-Duplex Call** — PersonaPlex hears and speaks at the same time; the relay forwards audio both ways, so Eimy can be interrupted
- **Learner Transcript** — faster-whisper `small.en` on CPU transcribes the learner; the text shows in the call
- **Call Limits** — time and silence limits warn one minute early and end the call with a reason
- **One Call at a Time** — The model server holds one call; a second connection gets `busy`
- **Typed WebSocket Transport** — Per-endpoint config, outbound queue with drop strategy, pluggable parsers; a dropped call ends and the learner starts a new one
- **Browser Avatar** — `AudioWorklet` captures 24kHz float32 audio; a Canvas2D orb reacts to mic volume; live transcript
- **Frozen Config** — Backend settings are immutable dataclasses; client state in Zustand stores

## Quick Start

### Prerequisites

- **Python** 3.10+ and **[uv](https://docs.astral.sh/uv/)**
- **Node.js** 22+ and **pnpm** 11.1.2+
- **Model server host** — one of:
  - Linux with an NVIDIA GPU (6 GB), `nvcc` and [Rust](https://rustup.rs) 1.88+
  - Apple Silicon Mac (arm64) with `uv`; setup downloads about 17 GB of weights

### Two-Command Setup

```bash
# Backend — install deps, create venv, set up the model server (on a Mac: duplex/scripts/setup-duplex.sh)
cd backend && scripts/setup.sh && source .venv/bin/activate && cd .. && server-duplex-rust/scripts/setup-duplex.sh

# Frontend — install deps, copy env
cd frontend && pnpm install && cp .env.example .env.local
```

#### Model downloads and `HF_TOKEN`

`setup-duplex.sh` downloads the model files from Hugging Face on both Linux and macOS and checks every file against a pinned sha256.

| Variable | Platform | Needed? | Effect |
|---|---|---|---|
| `HF_TOKEN` | Linux, macOS | Optional | A Hugging Face access token. Sent as a bearer header on every download, never on the command line. Helps with rate limits. No download needs it today |

```bash
export HF_TOKEN=hf_...   # create one at https://huggingface.co/settings/tokens
server-duplex-rust/scripts/setup-duplex.sh   # Mac: duplex/scripts/setup-duplex.sh
```

Weights come from the ungated mirror `kp-forks/personaplex-7b-v1` on a Mac, and from pinned `Codes4Fun` GGUF repos plus the mirror's audio codec on Linux. No Mac or GPU here? See [`server-duplex-rust/README.md`](server-duplex-rust/README.md) for a remote model server.

### Run

```bash
# Terminal 1 — model server (port 4100; on a Mac: duplex/scripts/run-duplex.sh)
server-duplex-rust/scripts/run-duplex.sh

# Terminal 2 — backend (port 4000)
cd backend && python -m app

# Terminal 3 — frontend (port 3000)
cd frontend && pnpm dev
```

Open `http://localhost:3000`, click **Start Call**, allow microphone access, and speak to Eimy.

### Access Points

| Service         | URL                                |
| --------------- | ---------------------------------- |
| Frontend        | http://localhost:3000              |
| Backend WS      | ws://localhost:4000/ws/transcriptions |
| Health Check    | http://localhost:4000/health        |

---

## Architecture

Dundie is a two-app repository — a Python FastAPI relay backend and a TanStack Start React frontend. The PersonaPlex model server lives beside them: `server-duplex-rust/` on Linux, `duplex/` on macOS. No monorepo tooling; each app is installed and run from its own directory.

```
dundie/
├── backend/                Python FastAPI relay — :4000
│   ├── app/
│   │   ├── main.py         FastAPI app, WS endpoint, lifespan
│   │   ├── config.py        Frozen dataclass config tree
│   │   ├── health/          GET /health
│   │   ├── call/            router, relay, transcript, limits, messages
│   │   └── prompts/         teachers/eimy-duplex.txt (persona)
│   ├── tests/               Unit tests (mocked, no GPU)
│   └── scripts/             setup.sh, release.py
├── server-duplex-rust/     PersonaPlex model server, Linux — :4100
│   ├── src/                Rust server and terminal client (Candle, CUDA)
│   ├── scripts/            setup-duplex.sh, run-duplex.sh, load-env.sh
│   └── tests/              script tests
├── duplex/                 PersonaPlex model server, macOS — :4100
│   ├── mlx/                MLX server (server.py) and patches
│   ├── scripts/            setup-duplex.sh, run-duplex.sh, load-env.sh
│   └── tests/              model server and script tests
└── frontend/               TanStack Start + React 19 browser client — :3000
    ├── src/
    │   ├── routes/          File-based router ("/" redirects to "/session")
    │   ├── router.tsx       TanStack Router + SSR/Query integration
    │   └── modules/
    │   ├── modules/voice-avatar/  pages, components, engine, hooks, libs/websocket, store
    │   └── shared/           shadcn/ui primitives, layout, styles, config, root-document, utils
    ├── public/worklets/audio-processor.js  24kHz float32 AudioWorklet
    └── docs/design-system-guide.md         Tailwind v4 + shadcn token reference
```

### Tech Stack

| Layer          | Technology                                                |
| -------------- | --------------------------------------------------------- |
| Frontend       | TanStack Start / React 19 / Vite 8 / Tailwind CSS v4 / shadcn/ui |
| State          | Zustand 5                                                  |
| Visualization  | Canvas2D                                                    |
| Backend        | FastAPI / Python 3.10+ / Uvicorn                          |
| Voice Model    | PersonaPlex 7B (Rust and Candle on Linux, MLX on macOS) / faster-whisper (learner transcript) |
| Transport      | WebSocket (binary audio + JSON control messages)           |
| Tooling        | uv (Python) / pnpm (JS) / Biome (lint+format) / mypy      |

---

## Apps

### Backend — `backend/`

FastAPI relay server. Each WebSocket call is relayed to the PersonaPlex model server, with a learner transcript and call limits.

```bash
cd backend
source .venv/bin/activate
python -m app                    # Start server on :4000
```

<details>
<summary>Development commands</summary>

```bash
pytest                                          # Full test suite (mocked, no GPU)
ruff check . && ruff format .                   # Lint + format
mypy app                                         # Type check
```

</details>

<details>
<summary>WebSocket message types</summary>

The browser sends binary frames: `float32` PCM, 24 kHz, mono. The server sends Eimy's audio as binary frames and everything else as JSON. Every JSON message is a Pydantic model in [`call/messages.py`](backend/app/call/messages.py), identified by `type`:

| `type`                 | Fields                                       | When                                |
| ---------------------- | -------------------------------------------- | ----------------------------------- |
| `session_ready`        | `session_id`, `latency_ms`                   | The model is ready                  |
| `speaking`             | `speaking`                                   | Eimy starts or stops talking        |
| `assistant_text`       | `text`                                       | A piece of Eimy's words             |
| `full_response`        | `text`, `latency_ms`, `done`                 | Eimy finished an utterance          |
| `full_transcription`   | `text`, `confidence`, `latency_ms`           | A learner utterance was transcribed |
| `call_warning`         | `reason`, `seconds_left`                     | A limit is one minute away          |
| `call_warning_cleared` |                                              | The learner spoke again             |
| `call_ended`           | `reason`                                     | A limit ended the call              |
| `overloaded`           | `latency_ms`                                 | The relay dropped audio under load  |
| `error`                | `code`, `message`, `retryable`, `latency_ms` | `busy`, model server error          |

`reason` is `time_limit` or `silence`. The relay only sends the `internal_error` code.

</details>

<details>
<summary>Configuration (frozen dataclasses)</summary>

All settings are `@dataclass(frozen=True)` in [`config.py`](backend/app/config.py). Edit defaults in source or set env vars (see `get_config()`).

| Config Group       | Key Settings                                               |
| ------------------ | ---------------------------------------------------------- |
| `AppConfig`        | `host=0.0.0.0`, `port=4000`, `cors_origins` (env: `CORS_ORIGINS`) |
| `AudioConfig`      | `sample_rate=24000`, `channels=1`, `dtype="float32"`      |
| `DuplexConfig`     | `host=127.0.0.1`, `port=4100`, `voice="VARF0"`            |
| `CallLimitsConfig` | `time_limit_s=900`, `silence_limit_s=180`, `warn_s=60`     |

</details>

📖 Full details: [`backend/README.md`](backend/README.md) · [`backend/AGENTS.md`](backend/AGENTS.md)

### Frontend — `frontend/`

TanStack Start + React 19 browser client. Captures mic audio via `AudioWorklet`, streams to the backend over WebSocket, renders a volume-reactive Canvas2D orb avatar, and displays a live transcript.

```bash
cd frontend
pnpm dev          # Dev server on :3000
pnpm build        # Production build → dist/
pnpm preview      # Preview built bundle
```

<details>
<summary>Development commands</summary>

| Script                | Command                                   | Description                                   |
| --------------------- | ----------------------------------------- | --------------------------------------------- |
| `dev`                 | `vite dev --port 3000`                    | Dev server with HMR, :3000                    |
| `build`               | `vite build`                              | Production build → `dist/`                    |
| `preview`             | `vite preview`                            | Serve built bundle                            |
| `test`                | `vitest run`                              | Run unit tests once                           |
| `e2e`                 | `playwright test -c e2e/playwright.config.ts` | Browser journeys; local only, not in CI   |
| `typecheck`           | `tsc --noEmit && tsc --noEmit -p e2e`     | Type check the app and the e2e suite          |
| `lint`                | `biome lint`                              | Lint with Biome                               |
| `format`              | `biome format`                            | Format with Biome                             |
| `check`               | `biome check`                             | Lint + format + import organize               |
| `generate:routerTree` | `pnpx @tanstack/router-cli generate`      | Regenerate the TanStack route tree            |

</details>

<details>
<summary>Environment variables</summary>

Loaded by Vite. Prefix is `VITE_` or `DD_` (see `vite.config.ts`). Copy from [`.env.example`](frontend/.env.example):

| Variable          | Default                    | Description                                                  |
| ----------------- | -------------------------- | ------------------------------------------------------------ |
| `DD_BACKEND_URL`  | `http://localhost:4000` (dev only) | Backend origin; WebSocket base derives from it. A production build must set it |
| `DD_WS_BASE_URL`  | `DD_BACKEND_URL` as `ws://…/ws` | Optional WebSocket base override                         |

</details>

<details>
<summary>Key components</summary>

| Component          | File                              | What it does                                |
| ------------------ | --------------------------------- | ------------------------------------------- |
| `VoiceAvatarPage`  | `modules/voice-avatar/pages/`     | The only page — start screen or call screen |
| `CallScreen`       | `modules/voice-avatar/components/` | Call UI: orb, transcript, Grammar Lab      |
| `HeroWaveCanvas`   | `modules/voice-avatar/components/` | Orb with Canvas2D rings, reactive to mic and Eimy |
| `GrammarLabPanel`  | `modules/voice-avatar/components/` | Grammar/vocab suggestions from live conversation |
| `CallControls`     | `modules/voice-avatar/components/` | Mute / end-call buttons                    |
| `call` session     | `modules/voice-avatar/engine/`    | Call lifecycle, mic, socket, playback behind ports |
| `useCallSnapshot`  | `modules/voice-avatar/hooks/`     | React view of the call session              |
| `AudioPlaybackService` | `modules/voice-avatar/libs/`  | Eimy audio chunk queue + gapless playback   |
| `WebSocketConnectionManager` | `modules/voice-avatar/libs/websocket/` | Multi-endpoint WebSocket manager |

</details>

📖 Full details: [`frontend/README.md`](frontend/README.md) · [`frontend/docs/design-system-guide.md`](frontend/docs/design-system-guide.md)

---

## Known Limitations

- CORS is `allow_origins=["*"]` with `allow_credentials=True` (`backend/app/main.py`). The `CORS_ORIGINS` setting is not wired in yet. Lock it down before production.
- No rate limiting on new WebSocket connections and no maximum size on incoming audio frames.
- The model remembers about 60 seconds of the call.
- One call at a time: the model server holds one call, a second connection gets `busy`.
- Grammar Lab is off. The backend no longer has grammar analysis ([ADR 0002](docs/adr/0002-stateless-feature-module-backend.md)), so the Grammar Lab tab in the browser stays empty.

For the full maintenance context — intentional lazy imports, removed old pipeline, stale docs — see:

- **Backend**: [`backend/AGENTS.md`](backend/AGENTS.md) (read before editing) · [`backend/README.md`](backend/README.md)
- **Frontend**: [`frontend/README.md`](frontend/README.md)
