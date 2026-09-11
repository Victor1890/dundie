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

Dundie is a real-time voice assistant for learning English. You speak naturally to **Emma** — an AI teacher persona — and it transcribes, replies in conversation, corrects your English mid-flow, and talks back. A browser client over WebSocket, a Python pipeline server, streaming end-to-end with a sub-1s latency target.

```
Browser mic ──AudioWorklet──▶  WebSocket  ──▶  Silero VAD ──▶ Faster-Whisper STT ──▶ Hallucination Filter
     ▲                                                                         │
     │                                                                         ▼
     └──── binary TTS chunks + JSON control ◀── faster-qwen3-tts ◀── OpenAI-compatible LLM
```

## Features

- **Real-Time Voice Pipeline** — Sub-1s latency target with streaming VAD → STT → LLM → TTS over WebSocket
- **Streaming End-to-End** — Partial STT during speech, chunked LLM tokens, streaming TTS audio — nothing waits for the whole turn
- **Single Backend Per Stage** — Silero VAD, Faster-Whisper STT, `faster-qwen3-tts` TTS — no toggles or fallback paths
- **Barge-In** — Speak while Emma is mid-response; the LLM/TTS streams abort and the pipeline resets
- **Echo Cancellation** — RMS-correlation against a TTS reference buffer stops Emma from hearing itself
- **Hallucination Filter** — Confidence, repetition, and known-artifact gating on STT output before it reaches the LLM
- **Grammar Lab** — Real-time grammar analysis and vocabulary suggestions during conversation, streamed as `grammar_insight` WebSocket messages
- **Per-Connection Isolation** — One `Pipeline` per WebSocket; no shared state across users; 30s reconnection grace pool
- **Typed WebSocket Transport** — Exponential backoff + jitter reconnection, outbound queue with drop strategy, pluggable parsers per endpoint
- **Browser Avatar** — `AudioWorklet` captures 24kHz float32 audio; a Canvas2D orb reacts to mic volume; karaoke-style scrolling transcript
- **Frozen Config** — Backend settings are immutable dataclasses; client state in Zustand stores
- **Auth + Sessions** — Cookie-based JWT auth, REST session creation, per-user session lock

## Quick Start

### Prerequisites

- **Python** 3.10+ and **[uv](https://docs.astral.sh/uv/)**
- **Node.js** 22+ and **pnpm** 11.1.2+
- **GPU strongly recommended** — STT on CPU is ~10x slower; TTS only works on CUDA or Apple Silicon (MPS, experimental)
- An **OpenAI-compatible LLM endpoint** reachable from the server (default `http://localhost:1234`, e.g. [LM Studio](https://lmstudio.ai/) or [Ollama](https://ollama.com/))
- Optional: `HF_TOKEN` — some gated HuggingFace models (Qwen3-TTS) need it to download

### Two-Command Setup

```bash
# Backend — install deps, create venv, predownload models
cd backend && ./setup.sh && source .venv/bin/activate

# Frontend — install deps, copy env
cd ../frontend && pnpm install && cp .env.example .env.local
```

### Run

```bash
# Terminal 1 — backend (port 4000)
cd backend && python -m app

# Terminal 2 — frontend (port 3000)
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

Dundie is a two-app repository — a Python FastAPI voice pipeline backend and a TanStack Start React frontend. No monorepo tooling; each app is installed and run from its own directory.

```
dundie/
├── backend/                Python FastAPI voice pipeline — :4000
│   ├── app/
│   │   ├── main.py         FastAPI app, WS endpoint, lifespan
│   │   ├── pipeline.py      VAD→STT→LLM→TTS orchestrator
│   │   ├── config.py        Frozen dataclass config tree
│   │   ├── models.py        9 Pydantic WebSocket message models
│   │   ├── errors.py        ErrorCode enum
│   │   ├── domains/         auth, users, session (router, service, handler, manager, repository)
│   │   ├── core/            silero_vad, stt, llm, grammar, tts, filters, echo_canceller, conversation, protocols
│   │   └── prompts/         teachers/emma.txt (persona), grammar/analyze.txt (grammar analysis)
│   ├── tests/               Unit (mocked) + integration (GPU/LLM)
│   ├── docs/                Module reference
│   ├── scripts/             release.py
│   └── setup.sh             One-command install + model predownload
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
| Voice Pipeline | Silero VAD / Faster-Whisper STT / faster-qwen3-tts TTS    |
| LLM            | OpenAI-compatible (httpx async streaming)                |
| Transport      | WebSocket (binary audio + JSON control messages)           |
| Tooling        | uv (Python) / pnpm (JS) / Biome (lint+format) / mypy      |

---

## Apps

### Backend — `backend/`

FastAPI voice pipeline server. One `Pipeline` per WebSocket connection orchestrates VAD → STT → hallucination filter → LLM → TTS with barge-in, echo cancellation, and conversation memory.

```bash
cd backend
source .venv/bin/activate
python -m app                    # Start server on :4000
```

<details>
<summary>Development commands</summary>

```bash
pytest                                          # Full test suite
pytest tests/test_pipeline_unit.py tests/test_errors.py tests/test_filters.py tests/test_reconnection.py
                                                # Unit tests only (mocked, no GPU)
ruff check . && ruff format .                   # Lint + format
mypy app                                         # Type check
```

> `test_llm.py` and `test_stt.py` are currently broken — see [`backend/AGENTS.md`](backend/AGENTS.md) for details.

</details>

<details>
<summary>WebSocket message types</summary>

All server→client messages are Pydantic models, identified by `type`:

| `type`                  | Fields                                    | When                            |
| ----------------------- | ----------------------------------------- | ------------------------------- |
| `partial_transcription` | `text`, `confidence`, `latency_ms`        | During speech, every ~800ms     |
| `full_transcription`    | `text`, `confidence`, `latency_ms`        | Speech ended and STT produced text |
| `chunk_response`        | `text`, `done`, `latency_ms`              | Per LLM token while streaming   |
| `full_response`         | `text`, `latency_ms`, `done`              | LLM stream finished             |
| `grammar_insight`       | `original`, `corrected`, `suggestions`, `latency_ms` | Grammar analysis result |
| `interrupted`           | `latency_ms`                              | User barge-in aborted response  |
| `error`                 | `code`, `message`, `retryable`, `latency_ms` | Any pipeline failure        |
| `overloaded`            | `latency_ms`                              | Server dropping audio frames    |
| `session_ready`         | `session_id`, `latency_ms`                | WS joined existing session      |

Error codes: `llm_timeout`, `llm_error`, `stt_error`, `tts_error`, `internal_error`

</details>

<details>
<summary>Configuration (frozen dataclasses)</summary>

All settings are `@dataclass(frozen=True)` in [`config.py`](backend/app/config.py). Edit defaults in source or set env vars (see `get_config()`).

| Config Group       | Key Settings                                               |
| ------------------ | ---------------------------------------------------------- |
| `AppConfig`        | `host=0.0.0.0`, `port=4000`, `reconnect_grace_period_s=30` |
| `AudioConfig`      | `sample_rate=24000`, `channels=1`, `dtype="float32"`      |
| `SileroVADConfig`  | `threshold=0.65`, `min_speech_ms=100`, `min_silence_ms=400` |
| `STTConfig`         | `model_size="base"`, `device="auto"`, `language="en"`     |
| `LLMConfig`        | `base_url=http://localhost:1234` (env: `LLM_BASE_URL`)     |
| `TTSConfig`        | `model_id="Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice"`, `speaker="Serena"` |
| `EchoCancellerConfig` | `enabled=true`, `buffer_ms=1000`, `similarity_threshold=0.6` |
| `FilterConfig`     | `enabled=true`, `min_confidence=0.3`, `max_repetition=3`   |
| `GrammarConfig`    | `enabled=true`, `model_id=""`, `temperature=0.3`, `timeout_s=30` |
| `LatencyConfig`    | `vad_ms=50`, `stt_ms=400`, `llm_ms=300`, `tts_ms=300`, `total_ms=1000` |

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

| Script     | Command           | Description                    |
| ---------- | ----------------- | ------------------------------ |
| `dev`      | `vite dev`        | Dev server with HMR, :3000     |
| `build`    | `vite build`      | Production build → `dist/`     |
| `preview`  | `vite preview`    | Serve built bundle             |
| `test`     | `vitest run`      | Run tests (no test files yet)  |
| `lint`     | `biome lint`      | Lint with Biome                |
| `format`   | `biome format`    | Format with Biome              |
| `check`    | `biome check`     | Lint + format + import organize |

</details>

<details>
<summary>Environment variables</summary>

Loaded by Vite. Prefix is `VITE_` or `DD_` (see `vite.config.ts`). Copy from [`.env.example`](frontend/.env.example):

| Variable          | Default                    | Description                                                  |
| ----------------- | -------------------------- | ------------------------------------------------------------ |
| `NODE_ENV`        | `development`             | `development` or `production`                                |
| `DD_PROXY`        | `false`                    | `"true"` routes API through frontend URL (dev proxy)        |
| `DD_FRONTEND_URL` | `http://localhost:3000`    | Frontend origin, used as API base when `DD_PROXY=true`       |
| `DD_BACKEND_URL`  | `http://localhost:4000`    | Backend origin, used as API base when `DD_PROXY=false`      |
| `DD_API_BASE_URL` | `/api`                     | REST API path prefix                                         |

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
| `AudioPlaybackService` | `modules/voice-avatar/libs/`     | TTS chunk queue + gapless playback          |
| `WebSocketConnectionManager` | `modules/voice-avatar/libs/websocket/` | Multi-endpoint WS with backoff + queue |

</details>

📖 Full details: [`frontend/README.md`](frontend/README.md) · [`frontend/docs/design-system-guide.md`](frontend/docs/design-system-guide.md)

---

## Third-Party Components & Licenses

<details>
<summary>Full list</summary>

### faster-qwen3-tts (fork pin: `Victor1890/faster-qwen3-tts@b2ceab8`)

The sole TTS backend, pinned in [`backend/pyproject.toml`](backend/pyproject.toml) to the `feat/mlx-silicon` fork branch, not upstream. Carries Apple Silicon (MPS) support pending upstream PR #119. Verify the fork's license and upstream merge status before redistributing.

### Silero VAD (MIT)

Loaded via `torch.hub` from [`snakers4/silero-vad`](https://github.com/snakers4/silero-vad). Wrapper in `backend/app/core/silero_vad.py`; model downloaded by `setup.sh`.

### Faster-Whisper (MIT)

[Systran/faster-whisper](https://github.com/SYSTRAN/faster-whisper). Used in `backend/app/core/stt.py` for all STT.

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

Model weights (Silero VAD, Qwen3-TTS) are downloaded from upstream at install time and licensed under their respective model-card terms — this project does not redistribute weights.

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
- `chunk_response` messages are silently ignored — only `full_response` reaches UI
- `runtime.ts` uses `process.env` in the browser and logs it
- Double mic capture (`useWebSocketStream` + `useAudioAnalyser` each call `getUserMedia`)

</details>

For the full maintenance context — intentional lazy imports, removed RMS-VAD / `qwen-tts` backends, broken tests, stale docs — see:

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