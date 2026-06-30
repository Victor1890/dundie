# Server & Session

**Files:** `main.py`, `session.py`

## FastAPI Server (`main.py`)

The HTTP and WebSocket entry point.

### Endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | Health check |
| `GET` | `/stats` | Config summary |
| `WS` | `/ws/transcriptions/{session_id}` | Voice assistant |

### /health

```bash
$ curl http://localhost:4000/health

{"status":"ok","device":"cuda"}
```

### /stats

```bash
$ curl http://localhost:4000/stats

{"status":"ok","config":{"vad_threshold":0.65,"stt_model":"large-v3-turbo","llm_model":"google/gemma-4-e2b"}}
```

### WebSocket Protocol

```
Client sends:   binary float32 audio (24kHz, mono)
Server sends:   {"type": "transcription", "text": "..."}
Server sends:   {"type": "response", "text": "...", "latency_ms": 150}
Server sends:   {"type": "error", "message": "..."}
```

### Lifecycle

```python
@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Startup: validate config, log device
    yield
    # Shutdown: log cleanup
```

---

## Session Handler (`session.py`)

Per-connection coordinator. One instance per WebSocket client.

### SessionState

```python
class SessionState(Enum):
    IDLE = auto()        # Waiting for audio
    LISTENING = auto()   # User speaking, buffering
    THINKING = auto()    # Generating response
    RESPONDING = auto()  # Response sent
```

### ResponseCallback

```python
class ResponseCallback(Protocol):
    async def __call__(self, message: dict) -> None: ...
```

Dependency-inverted send function. The WebSocket handler provides this.

### SessionHandler

```python
class SessionHandler:
    def __init__(self, config: AppConfig, send: ResponseCallback) -> None
    async def handle_audio(self, audio: torch.Tensor) -> None
    async def shutdown(self) -> None
    def interrupt(self) -> None
    @property
    def state(self) -> SessionState
    @property
    def is_responding(self) -> bool
    def get_stats(self) -> dict
```

### handle_audio() Flow

```
1. Echo cancellation check
   └─ Skip if within echo_cooldown_ms of last response

2. VAD processing
   ├─ JUST_STARTED → state = LISTENING
   │                 conversation.user_started_speaking()
   ├─ JUST_ENDED   → noise gate (skip if amplitude < 0.01)
   │                 STT in thread pool (asyncio.to_thread)
   │                 If non-empty transcript:
   │                   conversation.user_stopped_speaking(text)
   │                   generate_response()
   └─ SILENCE      → state = IDLE if conversation idle
```

### Barge-in

```python
def interrupt(self) -> None:
    if self._is_responding:
        self._interrupt_event.set()      # Signal to stop
        self._is_responding = False
        self._conversation.assistant_stopped_speaking("(interrupted)")
        self._assistant_stop_time = time.time()
        self._state = SessionState.IDLE
```

Checks `asyncio.Event` after LLM generation. If set, response is discarded.

### Echo Cancellation

Tracks `_assistant_stop_time`. Audio received within `echo_cooldown_ms` of the last response is silently discarded. Prevents the assistant from hearing its own output.

### get_stats()

```json
{
    "state": "IDLE",
    "uptime_s": 120.5,
    "audio_processed_s": 45.2,
    "vad_stats": {
        "is_speech": false,
        "buffer_size": 0,
        "accumulator_size": 0
    },
    "conversation_turns": 8
}
```

---

## Putting It Together

```python
# main.py WebSocket handler
@app.websocket("/ws/transcriptions/{session_id}")
async def ws_endpoint(websocket: WebSocket, session_id: str):
    await websocket.accept()

    async def send(message: dict):
        await websocket.send_json(message)

    handler = SessionHandler(_config, send)

    try:
        while True:
            data = await websocket.receive_bytes()
            audio = torch.frombuffer(data, dtype=torch.float32)
            asyncio.create_task(handler.handle_audio(audio))
    except WebSocketDisconnect:
        pass
    finally:
        await handler.shutdown()
```

Each connection gets its own `SessionHandler` with independent VAD, STT, LLM, and conversation state.
