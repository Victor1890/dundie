# Dundie Frontend

Browser client for the Dundie voice assistant. Talk to Eimy, your AI English teacher. Mic audio streams over WebSocket to the [backend](../backend/), which relays it to the PersonaPlex model server. Eimy's voice streams back and plays inline. Single-page app built on TanStack Start + React 19.

## Features

- **Real-time bidirectional audio.** Mic captured at 24 kHz float32 via `AudioWorklet`, sent as binary WS frames. Eimy's audio arrives as binary frames and plays through `AudioPlaybackService` with gapless scheduling.
- **Call engine.** `engine/` owns the call lifecycle (socket, mic, player) as plain TypeScript behind ports, so it is tested without a browser. React reads it through `useCallSnapshot`.
- **Typed WebSocket layer.** `WebSocketConnectionManager` + `WebSocketEndpointClient` with per-endpoint config, an outbound queue and pluggable parsers. A dropped call reconnects by itself, as a new conversation.
- **Live avatar.** `HeroWaveCanvas` shows Eimy as an apricot sphere ringed by Canvas2D waves, and the learner as a small sage sphere. The rings and the sage sphere follow the mic while you talk; the rings swell while Eimy speaks.
- **Live transcript.** `Transcript` lists the turns of the call (`You` and `Eimy`). Eimy's words appear as they arrive.
- **Grammar Lab panel.** Sidebar tab with grammar and vocabulary suggestions from `grammar_insight` messages. The backend does not send them now (Grammar Lab was removed from it), so the tab stays empty.
- **Silence limit.** A warning and an end-of-call notice when the learner is silent for too long (`call_warning`, `call_ended`), plus a mic warning when no sound arrives.
- **Dundie design system.** Cream paper, ink type and one apricot sphere, on Tailwind CSS v4. Light theme only. Full reference in [`DESIGN.md`](DESIGN.md).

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

### Docker

Start it with the rest: [Run with Docker](../README.md#run-with-docker).

- `Dockerfile` builds the static pages with `DD_BACKEND_URL=/`. The final image holds Caddy and `dist/client`, without Node.
- `Caddyfile` passes `/ws/*` to `backend:4000`. It serves `index.html` for every path that is not a file.
- The image does not use `.env.local`. A changed `DD_` variable needs a new build.

### Environment variables

Loaded by Vite. Prefix is `VITE_` or `DD_` (see `vite.config.ts` `envPrefix`). Copy from [`.env.example`](.env.example):

| Variable             | Default                        | Description                                                                 |
| -------------------- | ------------------------------ | --------------------------------------------------------------------------- |
| `DD_BACKEND_URL`     | `http://localhost:4000`        | Backend origin; the WebSocket base derives from it. `/` means the page's own address |
| `DD_WS_BASE_URL`     | `DD_BACKEND_URL` as `ws://…/ws` | Optional WebSocket base override                                            |

All variables are read once in `src/shared/config.ts`. Dev falls back to the defaults above. A production build fails without `DD_BACKEND_URL`. The build is static: `dist/client/index.html` serves every route. Do not set `NODE_ENV` in an env file: it turns the build into a development one.

## Architecture Overview

### How the pieces fit

- **Router** (`src/router.tsx`) creates a TanStack Router from the generated file-based route tree. Default preload on `intent`.
- **RootDocument** (`src/shared/root-document.tsx`) is the HTML shell: the grain filter for the spheres. Page title, description and link preview are in `src/routes/__root.tsx`.
- **Config** (`src/shared/config.ts`) reads `DD_BACKEND_URL` and `DD_WS_BASE_URL` once and builds the WebSocket base URL.
- **Call engine** (`src/modules/voice-avatar/engine/`):
  - `session.ts`: `createCallSession(ports, events)` tracks status (`idle` → `permission` until the mic is open → `connecting` → `live`; `permission` is skipped when the mic is already allowed), mute and mic warning. No browser APIs.
  - `runtime.ts`: `browserPorts`, the real WebSocket, mic (`getUserMedia` + `AudioWorklet`) and player.
  - `messages.ts`: `applyMessage` maps each server message onto the call store.
  - `call.ts`: the one `call` of the tab, and `endCall`.
- **Mic first.** The socket opens only after the browser opens the mic. The backend takes one call at a time, so an unanswered permission prompt must not hold it. If the browser has to ask, the start screen says "Waiting for microphone…".
- **Start screen until live.** The start screen stays until the model answers, and says "Connecting to Eimy…" meanwhile. Cancel stops the start. A call that cannot start says why on the same screen, beside the Start call button. The call screen only ever shows a live call.
- **Notices.** One at a time, most urgent first: the silence limit (it counts the last 10 seconds), then the mic warning, then the overload notice. `CallNotice` floats them over the call, so nothing moves when one comes or goes.
- **What to expect.** The start screen says the call may ask for the mic, and that it is not saved. Nothing decides who speaks first, so the app asks the learner to: the start screen offers a first line to say, and the call screen says "Say hello to start." until someone has spoken.
- **Call length.** Shown once the call is over. It includes time spent muted or reconnecting.
- **Transcript scrolling.** The list follows new words, until the learner scrolls up to reread. It follows again once they are back at the end.
- **Screen readers.** Focus moves to the heading when the screen changes, and the heading's name includes the notice. `CallAnnouncer` says when the call connects, is muted or has a mic problem. The transcript is not a live region: a screen reader would talk over Eimy.
- **Mic capture.** `runtime.ts` asks for the mic with echo cancellation and noise suppression (auto gain off), creates a 24 kHz `AudioContext`, loads `/worklets/audio-processor.js`, and forwards 4096-sample float32 chunks as binary frames (skipped when muted).
- **Playback.** `AudioPlaybackService` is created from the Start click, so the browser allows audio. It waits 150 ms before the first chunk, so a late one does not cut the sound.
- **Mic warnings.** `libs/mic-monitor.ts` runs in the browser only. It warns after 20 s without speech, or when the mic is too loud. It never ends a call.
- **Interruptions.** `libs/keep-running.ts` restarts audio that the system paused, such as for a phone call. If the browser needs a tap first, the call screen says "The sound is paused". Eimy's audio is dropped meanwhile, so she is not late afterwards. A lost mic is replaced by the next one the system offers; with none left, the call ends and says why.
- **Leaving by accident.** `libs/keep-awake.ts` keeps the screen on during a call. Pull-to-refresh is off, and the browser asks before a live call is closed or reloaded.
- **Endpoint.** The socket connects to `{wsUrl}/transcriptions`. The backend generates the `session_id` and sends it in `session_ready`.

### WebSocket layer

`WebSocketConnectionManager` (`libs/websocket/manager.ts`) registers named endpoints, resolves URLs, and fans out state/error events. `WebSocketEndpointClient` (`client.ts`) is the per-transport wrapper:

- States: `idle → connecting → open → reconnecting → closing → closed | failed`
- Reconnect: exponential backoff with optional jitter, stops on codes `1000` / `1008` or after `maxAttempts`. The call endpoint uses the defaults: up to 10 tries, in under a minute. `session.ts` ends the call instead when it was never live, or when it drops again before `session_ready`.
- Outbound queue: up to 200 messages buffered while disconnected, `oldest`-drop on overflow by default.
- Message parsing: pluggable `parseMessage` / `serializeMessage` per endpoint. The call endpoint branches on `ArrayBuffer` (audio) vs `Blob`/`string` (JSON).

### State

One Zustand store, `call.store.ts`, holds what the server told us: `turns`, `liveText`, `insights`, `speaking`, `warning`, `overload`, `startedAt`, and `ended` and `endedAfter` once a call is over. `turns` stay after the call so the learner can review them; the next call clears them. Call status, mute and mic warning live in the engine.

## WebSocket Protocol

The frontend connects to the backend's `/ws/transcriptions` endpoint. Message types are in `engine/types.ts` (`ServerMessage`); the backend side is in [`backend/app/call/messages.py`](../backend/app/call/messages.py).

### Client → Server

Binary `ArrayBuffer` frames: `Float32Array` PCM, **24 kHz**, mono, 4096-sample chunks (skipped when muted).

### Server → Client

| `type`                 | Store action                                                 |
| ---------------------- | ------------------------------------------------------------ |
| `session_ready`        | the call goes `live` and its length starts counting             |
| `full_transcription`   | add a `you` turn                                             |
| `assistant_text`       | append to Eimy's live text                                   |
| `speaking`             | set `speaking`                                               |
| `full_response`        | add an `eimy` turn, clear live text                          |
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

Shared with the Dundie website. Rules, tokens and components are in [`DESIGN.md`](DESIGN.md); read it before UI work.

- **Tokens** live in `src/shared/styles/globals.css` (Tailwind CSS v4, no `tailwind.config.js`). The top part is the same theme as the website; app-only styles go below the marker comment. Use the token classes: `bg-cream`, `text-ink`, `border-line`, `rounded-card`.
- **Two columns**: use the `split:` variant, not `lg:`. It also matches landscape windows from 40rem wide, such as a phone on its side or a zoomed laptop.
- **New type size?** Add its name to `src/shared/utils/functions/cn.ts` too, or `cn()` reads it as a color.
- **Font**: Inter Variable, self-hosted from `src/shared/styles/fonts/` and preloaded in `src/routes/__root.tsx`.
- **Shared parts**: `Button` (`dark`, `light`), `TextButton` (underlined text, for actions beside the main one) and `Sphere` (`apricot` is Eimy, `sage` is the learner). The spheres' paper grain is an SVG filter in `RootDocument`.
- **Error pages**: `NotFoundPage` and `ErrorPage` in `src/shared/components/message-page.tsx`, set as router defaults.
- **Icons**: `lucide-react`.

## Known Limitations

- A reconnected call is a new conversation: Eimy forgets what was said. The transcript stays on screen.
- If the backend has not noticed the drop yet, the new connection gets `busy` and the call ends.
- The backend allows one call at a time. A second connection gets a `busy` error.
- No rate limiting or frame-size cap on the backend yet. See [`../backend/README.md`](../backend/README.md).
