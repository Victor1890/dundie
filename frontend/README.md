# Dundie Frontend

Browser client for the Dundie voice assistant. Talk to Eimy, your AI English teacher. Mic audio streams over WebSocket to the [backend](../backend/), which relays it to the PersonaPlex model server. Eimy's voice streams back and plays inline. Single-page app built on TanStack Start + React 19.

## Features

- **Real-time bidirectional audio.** Mic captured at 24 kHz float32 via `AudioWorklet`, sent as binary WS frames. Eimy's audio arrives as binary frames and plays through `AudioPlaybackService` with gapless scheduling.
- **Call engine.** `engine/` owns the call lifecycle (socket, mic, player) as plain TypeScript behind ports, so it is tested without a browser. React reads it through `useCallSnapshot`.
- **Typed WebSocket layer.** `WebSocketConnectionManager` + `WebSocketEndpointClient` with per-endpoint config, an outbound queue and pluggable parsers. Reconnect is available but off for the call: a dropped call ends and the learner starts a new one.
- **Live avatar.** `HeroWaveCanvas` is a glowing orb ringed by Canvas2D waves. The rings follow mic volume while you talk and pulse while Eimy speaks.
- **Live transcript.** `Transcript` lists the turns of the call (`You` and `Eimy`). Eimy's words appear as they arrive.
- **Grammar Lab panel.** Sidebar tab with grammar and vocabulary suggestions from `grammar_insight` messages. The backend does not send them now (Grammar Lab was removed from it), so the tab stays empty.
- **Call limits.** Warnings and end-of-call notices for the time and silence limits (`call_warning`, `call_ended`), plus a mic warning when no sound arrives.
- **Dark Spotify-inspired design system.** Tailwind CSS v4 + shadcn/ui (new-york, neutral baseColor) with semantic `oklch` tokens. No light theme. Full reference in [`docs/design-system-guide.md`](docs/design-system-guide.md).
- **React Compiler.** `babel-plugin-react-compiler` enabled via Vite plugin for automatic memoization.

## Quick Start

### Prerequisites

- **Node.js 22+** (pinned in [`.nvmrc`](.nvmrc) to `v22.21.1`)
- **pnpm 11.1.2+** (pinned via `packageManager` in `package.json` and [`.npmrc`](.npmrc))
- **The backend running** on `http://localhost:4000` — see [`../backend/README.md`](../backend/README.md). Without it, the call fails to connect and shows an error.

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
| `DD_BACKEND_URL`     | `http://localhost:4000`        | Backend origin; the WebSocket base derives from it |
| `DD_WS_BASE_URL`     | `DD_BACKEND_URL` as `ws://…/ws` | Optional WebSocket base override                                            |

All variables are read once in `src/shared/config.ts`. Dev falls back to the defaults above. A production build must set `DD_BACKEND_URL`, or it throws at startup.

## Architecture Overview

### How the pieces fit

- **Router** (`src/router.tsx`) creates a TanStack Router from the generated file-based route tree with SSR+Query integration. Default preload on `intent`.
- **RootDocument** (`src/shared/root-document.tsx`) is the HTML shell: `<html className="dark">`, hardcoded dark mode, TanStack Devtools panel.
- **Config** (`src/shared/config.ts`) reads `DD_BACKEND_URL` and `DD_WS_BASE_URL` once and builds the WebSocket base URL.
- **Call engine** (`src/modules/voice-avatar/engine/`):
  - `session.ts`: `createCallSession(ports, events)` tracks status (`idle` → `connecting` → `live`), mute and mic warning. No browser APIs.
  - `runtime.ts`: `browserPorts`, the real WebSocket, mic (`getUserMedia` + `AudioWorklet`) and player.
  - `messages.ts`: `applyMessage` maps each server message onto the call store.
  - `call.ts`: the one `call` of the tab, with `startCall` and `endCall`.
- **Mic capture.** `runtime.ts` asks for the mic with echo cancellation and noise suppression (auto gain off), creates a 24 kHz `AudioContext`, loads `/worklets/audio-processor.js`, and forwards 4096-sample float32 chunks as binary frames (skipped when muted).
- **Playback.** `AudioPlaybackService` is created from the Start click, so the browser allows audio. It waits 150 ms before the first chunk, so a late one does not cut the sound.
- **Mic warnings.** `libs/mic-monitor.ts` runs in the browser only. It warns after 20 s without speech, or when the mic is too loud. It never ends a call.
- **Endpoint.** The socket connects to `{wsUrl}/transcriptions`. The backend generates the `session_id` and sends it in `session_ready`.

### WebSocket layer

`WebSocketConnectionManager` (`libs/websocket/manager.ts`) registers named endpoints, resolves URLs, and fans out state/error events. `WebSocketEndpointClient` (`client.ts`) is the per-transport wrapper:

- States: `idle → connecting → open → reconnecting → closing → closed | failed`
- Reconnect: exponential backoff with optional jitter, stops on codes `1000` / `1008` or after `maxAttempts`. The call endpoint sets `reconnect: { enabled: false }`.
- Outbound queue: up to 200 messages buffered while disconnected, `oldest`-drop on overflow by default.
- Message parsing: pluggable `parseMessage` / `serializeMessage` per endpoint. The call endpoint branches on `ArrayBuffer` (audio) vs `Blob`/`string` (JSON).

### State

One Zustand store, `call.store.ts`, holds what the server told us: `turns`, `liveText`, `insights`, `latency`, `speaking`, `thinking`, `warning`, `overload`, `ended`, `startedAt`. Call status, mute and mic warning live in the engine.

## WebSocket Protocol

The frontend connects to the backend's `/ws/transcriptions` endpoint. Message types are in `engine/types.ts` (`ServerMessage`); the backend side is in [`backend/app/call/messages.py`](../backend/app/call/messages.py).

### Client → Server

Binary `ArrayBuffer` frames: `Float32Array` PCM, **24 kHz**, mono, 4096-sample chunks (skipped when muted).

### Server → Client

| `type`                 | Store action                                                 |
| ---------------------- | ------------------------------------------------------------ |
| `session_ready`        | _(none)_, the call goes `live`                                |
| `full_transcription`   | add a `you` turn, set latency, `thinking`                    |
| `assistant_text`       | append to Eimy's live text                                   |
| `speaking`             | set `speaking`                                               |
| `full_response`        | add an `eimy` turn, clear live text, set latency             |
| `grammar_insight`      | add an insight                                               |
| `overloaded`           | flash an overload notice                                     |
| `call_warning`         | show the warning; `call_warning_cleared` hides it            |
| `call_ended`           | end the call with a reason                                   |
| `error`                | end the call with an error notice                            |
| *(binary frame)*       | `AudioPlaybackService.enqueueChunk(arrayBuffer)`             |

## Development

### Setup

```bash
pnpm install
pnpm dev          # vite dev on :3000, HMR
```

### Scripts

| Script                | Command                                       | What it does                              |
| --------------------- | --------------------------------------------- | ----------------------------------------- |
| `dev`                 | `vite dev --port 3000`                        | Start dev server with HMR                 |
| `build`               | `vite build`                                  | Production build → `dist/`                |
| `preview`             | `vite preview`                                | Serve the built bundle locally            |
| `test`                | `vitest run`                                  | Run unit tests once                       |
| `e2e`                 | `playwright test -c e2e/playwright.config.ts` | Browser journeys; local only, not in CI   |
| `typecheck`           | `tsc --noEmit && tsc --noEmit -p e2e`         | Type check the app and the e2e suite      |
| `lint`                | `biome lint`                                  | Lint with Biome                           |
| `format`              | `biome format`                                | Format with Biome                         |
| `check`               | `biome check`                                 | Lint + format + import organize           |
| `generate:routerTree` | `pnpx @tanstack/router-cli generate`          | Regenerate the TanStack route tree        |


### Testing

```bash
pnpm test         # vitest run, unit tests co-located as *.test.ts
pnpm e2e          # Playwright journeys in e2e/, local only
```

## Design System

Dark, Spotify-inspired. Documented in [`docs/design-system-guide.md`](docs/design-system-guide.md).

- **Tailwind CSS v4** via `@tailwindcss/vite` (no `tailwind.config.js` — CSS-first config in `src/shared/styles/globals.css`).
- **shadcn/ui** (new-york style, `neutral` baseColor, `cssVariables: true`). `components.json` points at `@/shared/components`.
- **Radix UI** primitives via the `radix-ui` umbrella package.
- **Semantic tokens**: `--background`, `--card`, `--muted`, `--foreground`, `--primary`, `--destructive`, etc. — all `oklch`. Light values exist but the root is dark by default and `<html className="dark">` in `RootDocument`.
- **Icons**: `lucide-react`.

The design-system guide has token tables, dark-mode notes, layout patterns, and a migration table from the old `--player-*` custom variables.

## Known Limitations

- The call does not reconnect. If the socket drops, the call ends and the learner starts a new one.
- The backend allows one call at a time. A second connection gets a `busy` error.
- No rate limiting or frame-size cap on the backend yet. See [`../backend/README.md`](../backend/README.md).
