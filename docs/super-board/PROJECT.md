# Dundie

Real-time voice assistant for learning English. The learner speaks to Eimy, an AI teacher, who answers by voice. Status: prototype.

How a call works and which models run: `AGENTS.md`. Call behaviour: `docs/specs/personaplex-integration.md`.

## Apps

| App | Stack | Port |
|---|---|---|
| `frontend/` | TanStack Start, React 19, Vite, Tailwind v4, Zustand, Biome | 3000 |
| `backend/` | Python 3.10+, FastAPI, faster-whisper on CPU, stateless (no database) | 4000 |
| `server-duplex/` | Rust, Candle, PersonaPlex 7B (`q4_k`), CUDA, Metal or CPU | 4100 |

## Test notes

- PersonaPlex needs Linux with a 6 GB NVIDIA GPU and CUDA, or an Apple Silicon Mac.
- Docker: `compose.yaml` on Linux, `compose.mac.yaml` on a Mac. On a Mac the model server runs outside Docker: start `server-duplex/scripts/start.sh` first.
- Unit tests in all three apps need no GPU and no model files.
- Models live in `server-duplex/.cache/`, or in `DUPLEX_HOME` when set. The build goes to `server-duplex/target/`.
- Live-model QA needs the GPU free. Run one model server at a time, in Docker or outside it.
- Docker publishes port 3000 only. Run `docker compose down` before you start the programs directly.
- Cards that need a person to speak to Eimy are labelled `qa` and stay in Backlog until the owner runs them.
- Terms: `GLOSSARY.md`.
