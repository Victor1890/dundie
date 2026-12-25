# Dundie

Real-time voice assistant for learning English. The learner speaks to Eimy, an AI teacher, who answers by voice. Status: prototype. `staging` is moving to PersonaPlex; see `docs/specs/personaplex-integration.md`.

## Apps

| App | Stack | Port |
|---|---|---|
| `backend/` | Python 3.10+, FastAPI, stateless (no database) | 4000 |
| `frontend/` | TanStack Start, React 19, Vite, Tailwind v4, Zustand, Biome | 3000 |

## Pipeline

Target on `staging`: browser mic, WebSocket, relay in FastAPI, local model server running PersonaPlex 7B (q4_k, Rust with Candle). Faster-Whisper on CPU transcribes the learner.

Old pipeline (still on `main`, being removed from `staging`): Silero VAD, Faster-Whisper STT, hallucination filter, OpenAI-compatible LLM, faster-qwen3-tts.

## Test notes

- PersonaPlex needs Linux with a 6 GB NVIDIA GPU and CUDA, or an Apple Silicon Mac. Run one model server at a time.
- Model and build files live in `server-duplex/.cache/`, or in `DUPLEX_HOME` when set. Live-model QA uses that copy and needs the GPU free (one model server at a time).
- Cards that need a person to speak to Eimy are labelled `qa` and stay in Backlog until the owner runs them.
- Terms: `GLOSSARY.md`.
- `backend/AGENTS.md` reports some backend tests failing. Confirm the baseline before blaming a change.
