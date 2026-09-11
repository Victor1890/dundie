# Module Documentation

Detailed reference for every module in the voice assistant pipeline.

## Quick Navigation

| Module | File | What it does |
|---|---|---|
| [Configuration](config.md) | `config.py` | All settings, defaults, and validation |
| [Core](core.md) | `core/` | VAD, STT, LLM, Grammar, and Conversation modules |
| [Server & Session](server.md) | `main.py`, `session.py` | FastAPI endpoints, WebSocket, session coordination |
| [Tests](tests.md) | `test/` | How to run and what each test covers |

## Data Flow

```
Audio chunk (24kHz float32)
    │
    ▼
┌─────────────┐     ┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│  config.py  │────▶│  core/vad   │────▶│  core/stt   │────▶│  core/llm   │
│  (settings) │     │  (detect)   │     │  (transcribe)│     │  (generate) │
└─────────────┘     └─────────────┘     └─────────────┘     └─────────────┘
                          │                    │                     │
                          │                    ▼                     │
                          │             ┌─────────────┐             │
                          │             │core/grammar │             │
                          │             │  (analyze)  │             │
                          │             └─────────────┘             │
                          ▼                                        ▼
                   ┌─────────────┐                         ┌─────────────┐
                   │  session.py │◀────────────────────────│ core/conv   │
                   │  (orchestrate)                         │  (history)  │
                   └─────────────┘                         └─────────────┘
                          │
                          ▼
                   ┌─────────────┐
                   │   main.py   │
                   │  (WebSocket)│
                   └─────────────┘
```
