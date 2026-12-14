# Dundie

Real-time voice assistant for learning English. User speaks to "Emma"; she transcribes, replies, corrects and talks back. Status: prototype.

## Apps

| App | Stack | Port |
|---|---|---|
| `backend/` | Python 3.10+, FastAPI, SQLAlchemy async (SQLite), cookie JWT auth | 4000 |
| `frontend/` | TanStack Start, React 19, Vite, Tailwind v4, Zustand, Biome | 3000 |

## Pipeline

Browser mic, WebSocket, Silero VAD, Faster-Whisper STT, hallucination filter, OpenAI-compatible LLM, faster-qwen3-tts.

## Test notes

- TTS needs CUDA (Apple Silicon experimental). Full voice flow needs an LLM endpoint, default `http://localhost:1234`.
- `backend/AGENTS.md` reports some backend tests failing. Confirm the baseline before blaming a change.
