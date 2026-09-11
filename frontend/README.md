# Dundie Frontend

Browser client for the Dundie voice assistant. Talk to Emma, your AI English teacher — mic audio streams over WebSocket to the [backend](../backend/), transcribed and answered in real time, and the response streams back as TTS audio you hear inline. Single-page app built on TanStack Start + React 19.

```
Browser mic ──AudioWorklet──▶  WebSocket  ──▶  backend (VAD → STT → LLM → TTS)
     ▲                                                         │
     └────── binary float32 TTS chunks + JSON control ◀────────┘
```

## Features

- **Real-time bidirectional audio.** Mic captured at 24 kHz float32 via `AudioWorklet`, sent as binary WS frames. TTS audio chunks received as binary frames and played back through a queued `AudioPlaybackService` with gapless scheduling.
- **Typed WebSocket layer.** `WebSocketConnectionManager` + `WebSocketEndpointClient` with per-endpoint config, exponential backoff reconnection (jitter, max-attempts, stop-retry close codes), and an outbound queue with oldest/newest drop strategy. Message format is `json` / `text` / `binary` with pluggable parsers/serializers.
- **Live avatar visualization.** `AuroraCanvas` — a Canvas2D orb whose scale tracks mic RMS volume, with halo + outer rings. Smoothed via `requestAnimationFrame`-driven easing.
- **Karaoke-style transcript.** `LyricsDisplay` scrolls and highlights the active assistant line in sync with call duration.
- **Grammar Lab panel.** Right-sidebar tab for real-time grammar/vocabulary suggestions. Receives `grammar_insight` WebSocket messages, stores them in a Zustand `grammar` store, and renders corrections, vocabulary, and tips inline.
- **Zustand stores.** Four independent stores — `voiceChat` (call state, mute, duration), `lyric` (assistant lines), `grammar` (grammar insights from live conversation), `user` (unused — see limitations).
- **Dark Spotify-inspired design system.** Tailwind CSS v4 + shadcn/ui (new-york, neutral baseColor) with semantic `oklch` tokens. No light theme. Full reference in [`docs/design-system-guide.md`](docs/design-system-guide.md).
- **React Compiler.** `babel-plugin-react-compiler` enabled via Vite plugin for automatic memoization.

## Quick Start

### Prerequisites

- **Node.js 22+** (pinned in [`.nvmrc`](.nvmrc) to `v22.21.1`)
- **pnpm 11.1.2+** (pinned via `packageManager` in `package.json` and [`.npmrc`](.npmrc))
- **The backend running** on `http://localhost:4000` — see [`../backend/README.md`](../backend/README.md). Without it, the WebSocket will reconnect forever and you'll hear no audio.

### Install & run

```bash
pnpm install
cp .env.example .env.local       # then edit if your backend is elsewhere
pnpm dev                         # vite dev server on http://localhost:3000
```

Open `http://localhost:3000`, click **Start Call**, allow mic access, and speak.

### Environment variables

Loaded by Vite. Prefix is `VITE_` or `DD_` (see `vite.config.ts` `envPrefix`). Copy from [`.env.example`](.env.example):

| Variable             | Default                        | Description                                                                 |
| -------------------- | ------------------------------ | --------------------------------------------------------------------------- |
| `NODE_ENV`           | `development`                  | `development` or `production`                                               |
| `DD_PROXY`           | `false`                        | `"true"` routes API calls through the frontend URL (Vite dev proxy); otherwise hits the backend directly |
| `DD_FRONTEND_URL`    | `http://localhost:3000`        | Frontend origin, used as the API base when `DD_PROXY=true`                  |
| `DD_BACKEND_URL`     | `http://localhost:4000`        | Backend origin, used as the API base when `DD_PROXY=false`                 |
| `DD_API_BASE_URL`    | `/api`                         | REST API path prefix appended to the service URL                           |

> **WebSocket URL is hardcoded.** `WebSocketConnectionManager` defaults to `ws://localhost:4000/ws` and reads `process.env.NEXT_PUBLIC_WEBSOCKET_BASE_URL` — a Next.js env var that doesn't exist in this Vite app. It will always fall back to the default. Set the backend URL correctly before deploying. See [Known Limitations](#known-limitations).

### Building for production

```bash
pnpm build       # vite build → dist/
pnpm preview     # preview built bundle locally
```

## Architecture Overview

### Component hierarchy

```
routes/__root.tsx                 RootDocument (html shell + TanStack devtools)
  └─ routes/index.tsx            "/" → redirect to "/session"
  └─ routes/session.tsx          "/session" → VoiceAvatarPage
     └─ MainLayout
        └─ VoiceAvatarPage       src/modules/voice-avatar/pages/index.tsx
           ├─ useCreateSession   POST /api/v1/sessions to get session_id
           ├─ useWebSocketStream  mic capture, WS send/receive, message routing
           ├─ useAudioAnalyser    RMS volume for visualizer
           ├─ AudioPlaybackService TTS chunk queue + gapless playback
           ├─ AuroraCanvas        Canvas2D orb visualization
           ├─ CallStatusHud       active-call status pill
           ├─ CallControls        mute / end-call buttons
           └─ TabSwitcher
              ├─ TranscriptTab → LyricsDisplay     karaoke transcript
              └─ GrammarLabPanel                   grammar/vocab suggestions
```

### How the pieces fit

- **Router** (`src/router.tsx`) creates a TanStack Router from the generated file-based route tree with SSR+Query integration (`setupRouterSsrQueryIntegration`). Default preload on `intent`.
- **RootDocument** (`src/modules/core/root-document.tsx`) is the HTML shell — `<html lang="en-US" className="dark">`. Hardcoded dark mode. Bundles the TanStack Devtools panel (Router + Query).
- **VoiceAvatarPage** is the single route. When `isCallActive` is false it renders `StartCallScreen`; when active it renders the split-panel call UI. Session creation uses `useCreateSession` which POSTs to `/api/v1/sessions` (cookie-authed) to get a `session_id`.
- **`useWebSocketStream`** is the data bus. On call start it:
  1. Acquires the mic via `getUserMedia` (echo cancellation + noise suppression + auto gain).
  2. Creates an `AudioContext` at **24 kHz**.
  3. Loads the `AudioWorklet` processor from `/worklets/audio-processor.js`.
  4. Connects `MediaStreamSource → AudioWorkletNode → destination`.
  5. The worklet posts 4096-sample float32 chunks; the hook forwards them as binary WS frames to the `transcriptions/{session_id}` endpoint (skipped when muted).
  6. Inbound binary frames → `AudioPlaybackService.enqueueChunk`. Inbound text frames → JSON-parsed and routed by `type`.
- **Message routing** in the page:
  - `interrupted` → stop playback, `setIsSpeaking(false)`, record latency
  - `full_response` → `setIsSpeaking(true)`, append `{id, text, time}` to lyrics store, record latency
  - `grammar_insight` → push `{original, corrected, suggestions}` to grammar store
  - `chunk_response` → record latency (streaming tokens not yet rendered)
  - `full_transcription` → record latency (user transcript not yet shown in UI)
  - `partial_transcription` → not handled (no UI for user transcripts yet)

### WebSocket layer

`WebSocketConnectionManager` (`src/modules/voice-avatar/libs/websocket/manager.ts`) registers named endpoints, resolves URLs, and fans out state/error events. `WebSocketEndpointClient` (`client.ts`) is the per-transport wrapper with:

- States: `idle → connecting → open → reconnecting → closing → closed | failed`
- Reconnect: exponential backoff `initialBackoffMs * 2^attempt` capped at `maxBackoffMs`, with optional full jitter. Stops on codes `1000` / `1008` or after `maxAttempts` (defaults: 500ms init, 8s max, 10 attempts).
- Outbound queue: up to 200 messages buffered while disconnected, `oldest`-drop on overflow by default.
- Message parsing: pluggable `parseMessage` / `serializeMessage` per endpoint; the `transcriptions` endpoint uses a custom async parser that branches on `ArrayBuffer` (audio) vs `Blob`/`string` (JSON).
- Auth: session_id is passed as a URL path parameter; the backend validates the `auth_token` cookie on WS connect.

### Audio pipeline

- **Capture.** `public/worklets/audio-processor.js` accumulates 4096 float32 samples per message, posted as a transferable `ArrayBuffer`. Runs off the main thread.
- **Playback.** `AudioPlaybackService` (`src/modules/voice-avatar/libs/audio-playback.ts`) wraps a 24 kHz `AudioContext`, decodes incoming `ArrayBuffer` chunks to `Float32Array`, and schedules them via `AudioBufferSourceNode` with monotonic `nextPlayTime` to avoid gaps. `stop()` cancels all scheduled nodes; `destroy()` closes the context.
- **Visualization.** `useAudioAnalyser` opens a *separate* `getUserMedia` stream + `AnalyserNode` (fftSize 256, smoothing 0.8) and pushes RMS volume on `requestAnimationFrame`. `AuroraCanvas` reads the smoothed volume and scales the orb.

> Two mic captures happen in parallel (`useWebSocketStream` for transport, `useAudioAnalyser` for visualization). Both request `echoCancellation`/`noiseSuppression`. Works, but double-allocates audio tracks.

### State

Three Zustand stores (`src/modules/voice-avatar/store/`):

| Store          | Purpose                                              | Used by                      |
| -------------- | ---------------------------------------------------- | ---------------------------- |
| `voiceChat`    | `isMuted`, `isListening`, `isSpeaking`, `isCallActive`, `callDuration`, `latency`, `sessionId` | `VoiceAvatarPage`, `useWebSocketStream` |
| `lyric`        | `ILyric[]` — assistant response lines with timestamps | `VoiceAvatarPage`, `TranscriptTab`, `GrammarLabPanel`     |
| `grammar`      | `GrammarInsight[]` — grammar corrections and suggestions | `VoiceAvatarPage`, `GrammarLabPanel` |
| `user`         | `IUser` — `{id, name, nickname}`                     | **Not used anywhere** — see limitations |

## WebSocket Protocol

The frontend speaks to the backend's `/ws/transcriptions/{session_id}` endpoint.

### Client → Server

| Direction  | Type    | Format                                                                 |
| ---------- | ------- | ---------------------------------------------------------------------- |
| Client→Sv  | Audio   | Binary `ArrayBuffer` frames: `Float32Array` PCM, **24 kHz**, mono, 4096-sample chunks (from the AudioWorklet) |

### Server → Client

Handled in `useWebSocketStream`'s `WsMessage` discriminated union:

| `type`                  | Handler action                                          |
| ----------------------- | ------------------------------------------------------- |
| `partial_transcription` | _(no handler — ignored)_                                |
| `full_transcription`    | record latency                                          |
| `chunk_response`        | record latency (streaming tokens not rendered)          |
| `full_response`         | `setIsSpeaking(true)`, push `{id, text, time}` to lyrics |
| `grammar_insight`       | push `{original, corrected, suggestions}` to grammar store |
| `interrupted`           | `AudioPlaybackService.stop()`, `setIsSpeaking(false)`   |
| `error`                 | logged via `onError`                                    |
| `overloaded`            | _(no handler — ignored)_                               |
| `session_ready`         | _(no handler — session_id already set)_                 |
| *(binary frame)*         | `AudioPlaybackService.enqueueChunk(arrayBuffer)`       |

> Session id is obtained from `POST /api/v1/sessions` (via `useCreateSession`) and set in the store before the WebSocket connects.

## Project Structure

```
frontend/
├── .cta.json                          TanStack Start scaffold manifest
├── .env.example                       env vars (DD_PROXY, DD_FRONTEND_URL, DD_BACKEND_URL, DD_API_BASE_URL)
├── .npmrc                             pnpm: save-exact, engine-strict, ignore-scripts, min-release-age
├── .nvmrc                             Node v22.21.1
├── biome.json                         Biome config: tabs, 120 cols, double quotes, semicolons
├── components.json                    shadcn/ui config: new-york style, neutral baseColor
├── package.json                       pnpm 11.1.2, React 19.2, Vite 8, TanStack Start, Tailwind 4
├── tsconfig.json                      strict, bundler resolution, verbatimModuleSyntax, @/* → ./src/*
├── vite.config.ts                     envPrefix VITE_/DD_, tailwindcss + tanstackStart + react-compiler + unplugin-fonts
├── docs/
│   └── design-system-guide.md         token reference, layout patterns, dark mode, shadcn integration
├── public/
│   └── worklets/
│       └── audio-processor.js         AudioWorkletProcessor (4096-sample float32 chunks)
└── src/
    ├── router.tsx                     createTanStackRouter + SSR/Query integration
    ├── routeTree.gen.ts               generated — do not edit
    ├── routes/
    │   ├── __root.tsx                 root route, <html className="dark">, title "Dundie - Your AI Teacher for Learning English"
    │   ├── index.tsx                  "/" → redirect to "/session"
    │   └── session.tsx               "/session" → MainLayout → VoiceAvatarPage
    └── modules/
        ├── core/
        │   ├── root-document.tsx       HTML shell + TanStack Devtools
        │   └── integrations/tanstack-query/   QueryClient context for router
        ├── ui/
        │   ├── components/             shadcn primitives (button, dialog, divider, input, label)
        │   │   ├── common/header.tsx
        │   │   └── layout/             default.tsx (Header + children), main.tsx
        │   ├── styles/globals.css      Tailwind v4 entry + semantic tokens (oklch)
        │   └── utils/                  cn() (clsx + tailwind-merge) + re-exports
        ├── utils/
        │   ├── constants/error-message.ts  Spanish-language error message map (legacy)
        │   └── functions/              fetch.ts (BaseFetchProvider), url.ts, websocket.ts, runtime.ts, time.ts
        └── voice-avatar/
            ├── constant.ts            ASSISTANT_NAME = "Emma"
            ├── types.ts                ChatMessage (unused — see limitations)
            ├── pages/index.tsx         VoiceAvatarPage — the only page
            ├── components/
             │   ├── AuroraCanvas.tsx    Canvas2D volume-reactive orb
            │   ├── Avatar.tsx           Canvas2D orb with idle/listening/speaking modes + CSS fallback
            │   ├── CallStatusHud.tsx    active-call pill + live latency
            │   ├── Controls.tsx         mute / end-call buttons
            │   ├── StartCallScreen.tsx  pre-call CTA
            │   ├── TranscriptTab.tsx    scroll wrapper
            │   ├── LyricsDisplay.tsx    karaoke-style scrolling transcript
            │   ├── GrammarLabPanel.tsx  grammar/vocab tab — renders live insights
            │   ├── PreCallModal.tsx     ⚠ unused (only in commented-out imports)
            │   ├── ChatDisplay.tsx       ⚠ unused
            │   ├── SupportRecognition.tsx ⚠ unused
            │   └── SyncIndicator.tsx     ⚠ unused
            ├── hooks/
            │   ├── useWebSocketStream.ts mic capture + WS send/receive + message routing
            │   ├── useAudioAnalyser.ts   separate mic stream → RMS volume for visualizer
            │   └── useSpeechRecognition.ts ⚠ dead — refs a store field that doesn't exist (see limitations)
            ├── libs/
            │   ├── audio-playback.ts     AudioPlaybackService (24k PCM queue + gapless schedule)
            │   └── websocket/            manager.ts, client.ts, interface.ts
            ├── services/
            │   ├── api.ts               SessionProvider extends BaseFetchProvider → /new_session ⚠ unused
            │   └── interface.ts         PayloadNewSession / ResponseOfferConnection
            ├── store/
            │   ├── voiceChat.store.ts   call state machine
            │   ├── lyric.store.ts        ILyric[] for transcript
            │   ├── grammar.store.ts      GrammarInsight[] for grammar insights
            │   ├── user.store.ts         ⚠ unused
            │   └── index.ts
            └── utils/format.ts
```

## Development

### Setup

```bash
pnpm install
pnpm dev          # vite dev on :3000, HMR
```

### Scripts

| Script         | Command         | What it does                          |
| -------------- | --------------- | ------------------------------------- |
| `dev`          | `vite dev --port 3000` | Start dev server with HMR       |
| `build`        | `vite build`    | Production build → `dist/`            |
| `preview`      | `vite preview`  | Serve the built bundle locally        |
| `test`         | `vitest run`    | Run tests once                        |
| `lint`         | `biome lint`    | Lint with Biome                       |
| `format`       | `biome format`  | Format with Biome                     |
| `check`        | `biome check`   | Lint + format + import organize       |

### Code style

- **Biome**, not ESLint/Prettier. Config in [`biome.json`](biome.json): tabs, 120-col width, double quotes, semicolons. `useExhaustiveDependencies` and `noTsIgnore` are off.
- **TypeScript strict mode** (`tsconfig.json`): `noUnusedLocals`, `noUnusedParameters`, `noFallthroughCasesInSwitch`, `verbatimModuleSyntax`, bundler resolution, `@/*` path alias to `./src/*`.
- **Path alias**: `@/` → `src/`. Configured in both `tsconfig.json` and `vite.config.ts` (`resolve.tsconfigPaths`).
- **Fonts**: Geist + Geist Mono + Inter loaded via `unplugin-fonts` (Google Fonts). Entry CSS imports `unfonts.css`.

### Testing

```bash
pnpm test         # vitest run
```

`vitest` is installed and `jsdom` + `@testing-library/react` are in devDeps, but there are **no test files in `src/`** today. `pnpm test` currently runs nothing. Add `*.test.tsx` files co-located with components to start.

## Design System

Dark, Spotify-inspired. Documented in [`docs/design-system-guide.md`](docs/design-system-guide.md).

- **Tailwind CSS v4** via `@tailwindcss/vite` (no `tailwind.config.js` — CSS-first config in `src/modules/ui/styles/globals.css`).
- **shadcn/ui** (new-york style, `neutral` baseColor, `cssVariables: true`). `components.json` points at `@/modules/ui/components`.
- **Radix UI** primitives via the `radix-ui` umbrella package.
- **Semantic tokens**: `--background`, `--card`, `--muted`, `--foreground`, `--primary`, `--destructive`, etc. — all `oklch`. Light values exist but the root is dark by default and `<html className="dark">` in `RootDocument`.
- **Icons**: `lucide-react`.

The design-system guide has token tables, dark-mode notes, layout patterns, and a migration table from the old `--player-*` custom variables.

## Known Limitations & Dead Code

This is a working prototype with several stubs and landmines. Verified against `main`:

### Dead code (never imported by the page)

- **`useSpeechRecognition`** — exported from `hooks/index.ts` but imported nowhere. Worse, it calls `setCurrentTranscript` and reads `currentTranscript` from `useVoiceChatStore`, but **`voiceChat.store.ts` has no `currentTranscript` field**. It will crash on first render. Don't wire it in without fixing the store.
- **`useUserStore`** (`user.store.ts`) — exported, never imported outside `store/index.ts`.
- **`sessionProvider` / `createNewSession`** (`services/api.ts`) — exported, never imported. The REST API path is unused; the app only talks to the WS endpoint.
- **`PreCallModal`** — only appears in commented-out imports in `pages/index.tsx`.
- **`ChatDisplay`**, **`SupportRecognition`**, **`SyncIndicator`** — components that exist but aren't rendered.
- **`ChatMessage`** (`types.ts`) — defined, never imported.

### Bugs / landmines

- **`chunk_response` ignored.** The `onTextReceived` switch early-returns on `chunk_response` (`if (data.type === "chunk_response") return;`), so streaming LLM tokens never reach the UI — only `full_response` is shown.
- **Audio context autoplay policy.** `AudioPlaybackService` constructs an `AudioContext` but never calls `resume()` on it. After `handleStartCall` (a user gesture) the context starts; but if the browser suspends it (e.g. tab switch), there's no resume path. Call `audioPlayerRef.current.resume()` after enqueue if you hit silence.

### Configuration holes

- **Hardcoded WebSocket URL.** `manager.ts` reads `process.env.NEXT_PUBLIC_WEBSOCKET_BASE_URL` (Next.js naming) and ignores the `DD_BACKEND_URL` env var. In this Vite app `process.env` is unavailable in the browser, so it always falls back to `ws://localhost:4000/ws`. Replace with `import.meta.env.DD_BACKEND_URL`-derived URL before deploying.
- **`runtime.ts` uses `process.env` in browser** and logs it (`console.log("process.env:", process.env)`). This will log `undefined` and throw for any key not in `window.dundie.__env__`. Unused by the voice flow, but remove or gate it before production.
- **Double mic capture.** `useWebSocketStream` and `useAudioAnalyser` each call `getUserMedia` independently — two audio tracks, two `AudioContext`s. Consolidate into one stream if you see permission prompts or echo.
- **No CORS/proxy for WS.** WebSocket doesn't enforce CORS, but the REST path (`BaseFetchProvider`) will hit the backend directly when `DD_PROXY=false`. Set `DD_PROXY=true` and wire a Vite proxy in `vite.config.ts` to avoid browser same-origin issues with the REST API (currently unused, but the infra is there).
- **Error message map is in Spanish** (`error-message.ts`). Inconsistent with the rest of the English UI.

## Contributing

This frontend is half of a two-repo project. The backend lives at [`../backend/`](../backend/). No `CONTRIBUTING.md` exists for the frontend yet — follow the Biome config for style and keep components under `modules/<feature>/{components,hooks,libs,services,store}`.

## Support

Open a GitHub issue at <https://github.com/Victor1890/dundie> with steps to reproduce, browser, and console logs (the WebSocket layer logs connection state and message errors to the console).