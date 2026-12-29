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

[Frontend](frontend/) | [Backend](backend/) | [Model server](server-duplex/) | [Design System](frontend/DESIGN.md)

</div>

---

Dundie is a real-time voice assistant for learning English. You speak naturally to **Eimy** — an AI teacher — who listens and speaks at the same time, so you can interrupt her. Everything runs on your own machine: a browser client, a Python relay, and a Rust server that holds the PersonaPlex speech model.

```
Browser mic ──AudioWorklet──▶  WebSocket  ──▶  relay  ──▶  PersonaPlex model server (:4100)
     ▲                                                              │
     └──────── Eimy's audio + JSON control (words, warnings) ◀──────┘
```

## Features

- **Full-duplex call** — Eimy hears and speaks at the same time, and stops when interrupted
- **Learner transcript** — your words show on screen shortly after you say them
- **Silence limit** — a call without learner speech gets a warning one minute early, then ends
- **Microphone warnings** — the browser tells you when it hears nothing or the mic is too loud
- **Live orb** — Eimy's avatar moves with your voice and hers
- **Local** — the models run on your machine and no call is saved

## Quick Start

### Prerequisites

For Docker, skip to [Run with Docker](#run-with-docker). Without it:

- **Python** 3.10+ and **[uv](https://docs.astral.sh/uv/)**
- **Node.js** 22+ and **pnpm** 11.1.2+
- **Model server host** — one of:
  - Linux with an NVIDIA GPU (6 GB), `nvcc` and [Rust](https://rustup.rs) 1.89+
  - Apple Silicon Mac (arm64) with Rust 1.89+

### Two-Command Setup

```bash
# Backend — install deps, create venv, set up the model server (about 5 GB of model files)
cd backend && uv sync --python 3.10 && cd .. && server-duplex/scripts/setup.sh

# Frontend — install deps, copy env
cd frontend && pnpm install && cp .env.example .env.local
```

#### Model downloads and `HF_TOKEN`

`server-duplex/scripts/setup.sh` downloads the model files from Hugging Face on both Linux and macOS and checks every file against a pinned sha256.

| Variable | Platform | Needed? | Effect |
|---|---|---|---|
| `HF_TOKEN` | Linux, macOS | Optional | A Hugging Face access token. Sent as a bearer header on every download, never on the command line. Helps with rate limits. No download needs it today |

```bash
export HF_TOKEN=hf_...   # create one at https://huggingface.co/settings/tokens
server-duplex/scripts/setup.sh
```

Weights come from pinned `Codes4Fun` GGUF repos, and the audio codec from `kyutai/mimi`. No Mac or GPU here? See [`server-duplex/README.md`](server-duplex/README.md) for a remote model server.

### Run

```bash
# Terminal 1 — model server (port 4100)
server-duplex/scripts/start.sh

# Terminal 2 — backend (port 4000)
cd backend && uv run app

# Terminal 3 — frontend (port 3000)
cd frontend && pnpm dev
```

Open `http://localhost:3000`, click **Start Call**, allow microphone access, and speak to Eimy.

### Run with Docker

| Machine | Compose file | Model server runs on |
| --- | --- | --- |
| Linux with an NVIDIA GPU (RTX 30 or newer, 6 GB) | `compose.yaml` | the GPU |
| Apple Silicon Mac | `compose.mac.yaml` | the Apple GPU, outside Docker |

#### Linux

```bash
docker compose up --build    # Ctrl-C stops it; add -d to run in the background
```

- Needs Docker with Compose, the NVIDIA driver and `nvidia-container-toolkit` (Arch: `sudo pacman -S nvidia-container-toolkit`).
- `nvidia-ctk cdi list` must show `nvidia.com/gpu=all`.
- The first build downloads about 1 GB of CUDA packages.
- The first start downloads about 5 GB of model files to `server-duplex/.cache`, the folder that `setup.sh` uses.

#### macOS

```bash
server-duplex/scripts/setup.sh    # once: builds the model server and downloads about 5 GB of model files
server-duplex/scripts/start.sh    # terminal 1: keep it running

docker compose -f compose.mac.yaml up --build    # terminal 2: Ctrl-C stops it; add -d to run in the background
```

- Needs Docker Desktop and Rust 1.89+. No Node or Python.
- The model server runs outside Docker, because containers on a Mac cannot use the Apple GPU.
- The backend container reaches it at `host.docker.internal:4100`.
- `dundie-backend-1 is unhealthy` after 2 minutes means the model server is off. Start it, run `docker compose -f compose.mac.yaml down`, then `up` again.

#### On both

- Open `http://localhost:3000`. It is the only published port, and only on this machine.
- The page opens once the model is loaded.
- Stop `pnpm dev` first: it uses the same port.
- Your own words appear on screen after the first call has downloaded the transcript model (about 480 MB).

What starts, in this order:

| Service | Job | Ready when |
| --- | --- | --- |
| `server-duplex-setup` (Linux) | Downloads missing model files and checks every file's sha256 | it exits |
| `duplex` (Linux) | The model server | the model is loaded |
| `backend` | The relay and the learner's transcript | it reaches the model server |
| `frontend` | Caddy: serves the page and passes `/ws` to the backend | it runs |

Settings:

- Docker does not read the `.env` files of the three programs.
- Backend settings go under `environment` in `compose.yaml`. The Mac file takes them from there, except `DUPLEX_HOST`.
- Linux: `DUPLEX_HOME` (model folder) and `HF_TOKEN` come from your shell.
- There is no hot reload. After a code change, rebuild.

On a Mac, write `docker compose -f compose.mac.yaml` in place of `docker compose`:

| Task | Command |
| --- | --- |
| Start in the background | `docker compose up --build -d` |
| Rebuild one program | `docker compose up --build -d backend` (or `frontend`; on Linux also `duplex`) |
| State and health | `docker compose ps -a` |
| Logs of one service | `docker compose logs -f backend` (or any service above) |
| Stop, and free the GPU on Linux | `docker compose down` |
| Also delete the transcript model | `docker compose down -v` |

On a Mac, Ctrl-C in the terminal of `start.sh` stops the model server.

`down` keeps the 5 GB of model files. They are in `server-duplex/.cache`, not in Docker.

### Access Points

With Docker, only the frontend address works. Without it:

| Service         | URL                                |
| --------------- | ---------------------------------- |
| Frontend        | http://localhost:3000              |
| Backend WS      | ws://localhost:4000/ws/transcriptions |
| Health Check    | http://localhost:4000/health        |

---

## Architecture

Three programs, each with its own directory and `Dockerfile`. There is no monorepo tooling.

| Program | Port | Stack | Job |
| --- | --- | --- | --- |
| [`frontend/`](frontend/README.md) | 3000 | TanStack Start, React 19, Tailwind CSS v4, Zustand | Captures the microphone, plays Eimy, shows the call |
| [`backend/`](backend/README.md) | 4000 | Python 3.10+, FastAPI | Relays audio both ways, transcribes the learner, ends silent calls |
| [`server-duplex/`](server-duplex/README.md) | 4100 | Rust, Candle (CUDA, Metal or CPU) | Runs the speech model |

### A call, step by step

1. You click **Start Call**. The browser opens a WebSocket to the backend, through Caddy in Docker.
2. The backend sends Eimy's voice and prompt to the model server, which gets ready in a few seconds.
3. Your microphone streams to the backend, which passes it on in 80 ms frames.
4. For each frame the model server returns 80 ms of Eimy's audio, and her words as text.
5. The browser plays the audio and shows the words.
6. In parallel, the backend transcribes what you said on the CPU.

### Models

| Model | Where | Job |
| --- | --- | --- |
| PersonaPlex 7B, 4-bit | model server, GPU (CPU in Docker on a Mac) | Listens, thinks and speaks as Eimy |
| Mimi codec | model server, with PersonaPlex | Turns audio into tokens and back |
| faster-whisper `small.en` | backend, CPU | Writes down what the learner said |

Files, sampling values and measured speed: [`server-duplex/README.md`](server-duplex/README.md#models).

## Known Limitations

- One call at a time. A second connection gets `busy`.
- The model remembers about 60 seconds of the call.
- A dropped call reconnects, but as a new conversation: Eimy forgets what was said.
- Eimy rarely corrects grammar out loud, and the transcript can silently fix your mistakes.
- The Grammar Lab tab is empty: the backend has no grammar analysis ([ADR 0002](docs/adr/0002-stateless-feature-module-backend.md)).
- Not ready for production: any website can open a call, and there is no rate limit or frame size limit.

## Documentation

| Topic | File |
| --- | --- |
| Backend: messages, settings, tests | [`backend/README.md`](backend/README.md) |
| Model server: models, protocol, settings | [`server-duplex/README.md`](server-duplex/README.md) |
| Client: call engine, state, scripts | [`frontend/README.md`](frontend/README.md) |
| Call behaviour in detail | [`docs/specs/personaplex-integration.md`](docs/specs/personaplex-integration.md) |
| Design decisions | [`docs/adr/`](docs/adr/) |
| Project terms | [`GLOSSARY.md`](GLOSSARY.md) |
| Rules for coding agents | [`AGENTS.md`](AGENTS.md) |
