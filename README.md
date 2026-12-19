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

Dundie is a real-time voice assistant for learning English. You speak naturally to **Emma** — an AI teacher persona — and it transcribes, replies in conversation, corrects your English mid-flow, and talks back. A browser client over WebSocket, a Python relay server in front of the PersonaPlex model server, full duplex end to end.

```
Browser mic ──AudioWorklet──▶  WebSocket  ──▶  relay  ──▶  PersonaPlex model server (:4100)
     ▲                                                              │
     └──────── Emma's audio + JSON control (words, warnings) ◀──────┘
```

## Features

- **Full-Duplex Call** — PersonaPlex hears and speaks at the same time; the relay forwards audio both ways, so Emma can be interrupted
- **Learner Transcript** — faster-whisper `small.en` on CPU transcribes the learner for the saved history
- **Call Limits** — time and silence limits warn one minute early and end the call with a reason
- **Grammar Lab** — Off by default (`GRAMMAR_ENABLED=true` turns it on): grammar analysis through an OpenAI-compatible LLM, streamed as `grammar_insight` WebSocket messages
- **One Call at a Time** — The model server holds one call; a second connection gets `busy`
- **Typed WebSocket Transport** — Exponential backoff + jitter reconnection, outbound queue with drop strategy, pluggable parsers per endpoint
- **Browser Avatar** — `AudioWorklet` captures 24kHz float32 audio; a Canvas2D orb reacts to mic volume; karaoke-style scrolling transcript
- **Frozen Config** — Backend settings are immutable dataclasses; client state in Zustand stores
- **Auth + Sessions** — Cookie-based JWT auth, REST session creation, per-user session lock

## Quick Start

### Prerequisites

- **Python** 3.10+ and **[uv](https://docs.astral.sh/uv/)**
- **Node.js** 22+ and **pnpm** 11.1.2+
- **NVIDIA GPU, `nvcc` and `cmake`** — for the PersonaPlex model server (`backend/scripts/setup-duplex.sh`)
- Optional: an **OpenAI-compatible LLM endpoint** for Grammar Lab (default `http://localhost:1234`, e.g. [LM Studio](https://lmstudio.ai/) or [Ollama](https://ollama.com/))

### Two-Command Setup

```bash
# Backend — install deps, create venv, build the model server
cd backend && scripts/setup.sh && source .venv/bin/activate && scripts/setup-duplex.sh

# Frontend — install deps, copy env
cd ../frontend && pnpm install && cp .env.example .env.local
```

### Run

```bash
# Terminal 1 — model server (port 4100)
cd backend && scripts/run-duplex.sh

# Terminal 2 — backend (port 4000)
cd backend && python -m app

# Terminal 3 — frontend (port 3000)
cd frontend && pnpm dev
```

Open `http://localhost:3000`, click **Start Call**, allow microphone access, and speak to Emma.

### Access Points

| Service         | URL                                |
| --------------- | ---------------------------------- |
| Frontend        | http://localhost:3000              |
| Backend WS      | ws://localhost:4000/ws/transcriptions/{session_id} |
| Health Check    | http://localhost:4000/health        |

---

## Architecture

Dundie is a two-app repository — a Python FastAPI relay backend and a TanStack Start React frontend. No monorepo tooling; each app is installed and run from its own directory.

```
dundie/
├── backend/                Python FastAPI relay — :4000
│   ├── app/
│   │   ├── main.py         FastAPI app, WS endpoint, lifespan
│   │   ├── config.py        Frozen dataclass config tree
│   │   ├── health/          GET /health
│   │   ├── call/            router, relay, transcript, limits, messages
│   │   └── prompts/         teachers/emma-duplex.txt (persona)
│   ├── tests/               Unit tests (mocked, no GPU)
│   ├── docs/                Module reference
│   ├── duplex/              patched moshi.cpp server and patches
│   └── scripts/             setup.sh, setup-duplex.sh, run-duplex.sh, release.py
└── frontend/               TanStack Start + React 19 browser client — :3000
    ├── src/
    │   ├── routes/          File-based router ("/" redirects to "/session")
    │   ├── router.tsx       TanStack Router + SSR/Query integration
    │   └── modules/
    │       ├── voice-avatar/  pages, components, hooks, libs/websocket, store, services
    │       ├── ui/           shadcn/ui primitives, layout, styles
    │       ├── core/         root-document, tanstack-query integration
    │       └── utils/        fetch, url, websocket, runtime helpers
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
| Voice Model    | PersonaPlex 7B (patched moshi.cpp) / faster-whisper (learner transcript) |
| LLM (Grammar Lab) | OpenAI-compatible (httpx async streaming)             |
| Transport      | WebSocket (binary audio + JSON control messages)           |
| Tooling        | uv (Python) / pnpm (JS) / Biome (lint+format) / mypy      |

---

## Apps

### Backend — `backend/`

FastAPI relay server. Each WebSocket call is relayed to the PersonaPlex model server, with a learner transcript, call limits and saved history.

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

The browser sends binary frames: `float32` PCM, 24 kHz, mono. The server sends Emma's audio as binary frames and everything else as JSON. Every JSON message is a Pydantic model in [`call/messages.py`](backend/app/call/messages.py), identified by `type`:

| `type`                 | Fields                                       | When                                |
| ---------------------- | -------------------------------------------- | ----------------------------------- |
| `session_ready`        | `session_id`, `latency_ms`                   | The model is ready                  |
| `speaking`             | `speaking`                                   | Emma starts or stops talking        |
| `assistant_text`       | `text`                                       | A piece of Emma's words             |
| `full_response`        | `text`, `latency_ms`, `done`                 | Emma finished an utterance          |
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
| `AppConfig`        | `host=0.0.0.0`, `port=4000`                                |
| `AudioConfig`      | `sample_rate=24000`, `channels=1`, `dtype="float32"`      |
| `DuplexConfig`     | `host=127.0.0.1`, `port=4100`, `voice="VARF0"`            |
| `CallLimitsConfig` | `time_limit_s=900`, `silence_limit_s=180`, `warn_s=60`     |
| `LLMConfig`        | `base_url=http://localhost:1234` (env: `LLM_BASE_URL`)     |
| `GrammarConfig`    | `enabled=false`, `model_id=""`, `temperature=0.3`, `timeout_s=30` |

</details>

📖 Full details: [`backend/README.md`](backend/README.md) · [`backend/AGENTS.md`](backend/AGENTS.md)

### Frontend — `frontend/`

TanStack Start + React 19 browser client. Captures mic audio via `AudioWorklet`, streams to the backend over WebSocket, renders a volume-reactive Canvas2D orb avatar, and displays a karaoke-style scrolling transcript.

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
| `NODE_ENV`        | `development`             | `development` or `production`                                |
| `DD_BACKEND_URL`  | `http://localhost:4000`    | Backend origin; WebSocket base derives from it            |

</details>

<details>
<summary>Key components</summary>

| Component          | File                              | What it does                                |
| ------------------ | --------------------------------- | ------------------------------------------- |
| `VoiceAvatarPage`  | `modules/voice-avatar/pages/`     | The only page — call UI, message routing    |
| `AuroraCanvas`     | `modules/voice-avatar/components/` | Canvas2D orb reactive to mic volume     |
| `LyricsDisplay`    | `modules/voice-avatar/components/` | Karaoke-style scrolling transcript         |
| `GrammarLabPanel`  | `modules/voice-avatar/components/` | Grammar/vocab suggestions from live conversation |
| `CallControls`     | `modules/voice-avatar/components/` | Mute / end-call buttons                    |
| `useWebSocketStream` | `modules/voice-avatar/hooks/`    | Mic capture, WS send/receive, message routing |
| `useAudioAnalyser` | `modules/voice-avatar/hooks/`    | RMS volume for visualizer                   |
| `AudioPlaybackService` | `modules/voice-avatar/libs/`     | Emma audio chunk queue + gapless playback          |
| `WebSocketConnectionManager` | `modules/voice-avatar/libs/websocket/` | Multi-endpoint WS with backoff + queue |

</details>

📖 Full details: [`frontend/README.md`](frontend/README.md) · [`frontend/docs/design-system-guide.md`](frontend/docs/design-system-guide.md)

---

## Third-Party Components & Licenses

<details>
<summary>Full list</summary>

### Faster-Whisper (MIT)

[Systran/faster-whisper](https://github.com/SYSTRAN/faster-whisper). Used in `backend/app/call/transcript.py` for the learner transcript.

### shadcn/ui, Radix UI, Tailwind CSS v4 (MIT)

UI primitives follow the shadcn/ui "new-york" style with `neutral` baseColor. Tailwind v4 via `@tailwindcss/vite` (CSS-first config). See [`frontend/components.json`](frontend/components.json).

### TanStack Start, React 19, Vite 8 (MIT)

Framework stack for the browser client.

### Lucide Icons (ISC)

[lucide-react](https://lucide.dev/) — icons throughout the call UI.

### Emma Persona Prompt (original work)

The system prompt at [`backend/app/prompts/teachers/emma.txt`](backend/app/prompts/teachers/emma.txt) — Emma, an English teacher for adults A2→B2 — is original to this project.

</details>

## License

MIT License — see [LICENSE](LICENSE).

This project bundles third-party code under MIT, ISC, BSD-3-Clause, Apache-2.0, and LGPL-2.1 licenses. See [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md) for the full list with copyright holders.

Model weights (PersonaPlex, faster-whisper) are downloaded from upstream at install time and licensed under their respective model-card terms — this project does not redistribute weights.

---

## Known Limitations

A working prototype with several stubs and landmines:

- Hardcoded LLM API key default (`"lm-studio-api-key"`) in `backend/app/config.py`
- Session reconnection not bound to the original client (`session_id` only)
- Wide-open CORS (`allow_origins=["*"]` + `allow_credentials=True`)
- Frontend WebSocket URL is hardcoded (reads Next.js env var in a Vite app)
- `useSpeechRecognition` hook is broken (refs a store field that doesn't exist)
- Several unused frontend components/hooks

<details>
<summary>Full limitation list</summary>

**Backend:**
- Hardcoded `api_key` default; no `.env.example`
- Session reconnection resumes by `session_id` alone — no client binding
- CORS `allow_origins=["*"]` with `allow_credentials=True` (spec-rejected)
- No rate limiting on WebSocket connections
- No max-frame-size check on incoming binary audio

**Frontend:**
- WebSocket URL hardcoded — `manager.ts` reads `NEXT_PUBLIC_WEBSOCKET_BASE_URL` (Next.js naming) which doesn't exist in Vite
- `useSpeechRecognition` calls `setCurrentTranscript` which doesn't exist on `VoiceChatState` — will crash if wired in
- Dead code: `PreCallModal`, `ChatDisplay`, `SupportRecognition`, `SyncIndicator`, `useUserStore`, `sessionProvider`, `ChatMessage` type
- `runtime.ts` uses `process.env` in the browser and logs it
- Double mic capture (`useWebSocketStream` + `useAudioAnalyser` each call `getUserMedia`)

</details>

For the full maintenance context — intentional lazy imports, removed old pipeline, stale docs — see:

- **Backend**: [`backend/AGENTS.md`](backend/AGENTS.md) (read before editing) · [`backend/README.md`](backend/README.md)
- **Frontend**: [`frontend/README.md`](frontend/README.md)

---

## Contributing

1. Review [`backend/AGENTS.md`](backend/AGENTS.md) before touching the backend — it covers lazy-import rationale, session isolation guarantees, and known landmines
2. Create a feature branch from `main`
3. Backend: run `ruff check . && ruff format . && mypy app` before pushing
4. Frontend: run `pnpm check` (Biome) before pushing
5. Keep PRs focused — one logical change per PR
6. Open a pull request

Backend conventions: Conventional Commits (`feat:`, `fix:`, `refactor:`, …), Google-style docstrings, `logging` (never `print()`). See [`backend/CONTRIBUTING.md`](backend/CONTRIBUTING.md).