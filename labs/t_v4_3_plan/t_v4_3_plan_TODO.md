# TODO: Voice Assistant — VAD → STT → LLM

Scope: Voice understanding with Ollama LLM (text output only, no TTS)
No direct copying — architecture inspired by but not duplicated from external projects

---

## Phase 0: Project Structure & Configuration

### 0.1 Create package structure
- [ ] Create `engine/` package for core components
- [ ] Create `conversation/` package for state management
- [ ] Add `__init__.py` with `__all__` exports in each package

### 0.2 Rewrite configuration (`config.py`)
- [ ] Replace `pydantic_settings.BaseSettings` with immutable dataclasses:
  ```python
  from dataclasses import dataclass, field

  @dataclass(frozen=True)
  class AudioConfig:
      sample_rate: int = 24000
      chunk_duration_ms: int = 100
      channels: int = 1
      dtype: str = "float32"

  @dataclass(frozen=True)
  class VADConfig:
      threshold: float = 0.65
      min_speech_ms: int = 200
      min_silence_ms: int = 350
      speech_pad_ms: int = 30
      sample_rate: int = 16000  # Silero native rate
      min_audio_energy: float = 0.02
      echo_cooldown_ms: int = 150

  @dataclass(frozen=True)
  class STTConfig:
      model_size: str = "large-v3-turbo"
      device: str = "auto"
      compute_type: str = "float16"
      language: str = "en"
      beam_size: int = 1
      vad_filter: bool = True

  @dataclass(frozen=True)
  class LLMConfig:
      provider: str = "ollama"
      model_id: str = "llama3.2:3b"
      base_url: str = "http://localhost:11434"
      max_new_tokens: int = 150
      temperature: float = 0.8
      top_p: float = 0.92
      timeout_s: float = 3.0
      system_prompt: str = ""

  @dataclass(frozen=True)
  class LatencyConfig:
      vad_target_ms: int = 50
      stt_target_ms: int = 400
      llm_ttft_target_ms: int = 300
      total_target_ms: int = 800

  @dataclass(frozen=True)
  class AppConfig:
      audio: AudioConfig = field(default_factory=AudioConfig)
      vad: VADConfig = field(default_factory=VADConfig)
      stt: STTConfig = field(default_factory=STTConfig)
      llm: LLMConfig = field(default_factory=LLMConfig)
      latency: LatencyConfig = field(default_factory=LatencyConfig)
      host: str = "0.0.0.0"
      port: int = 4000
  ```
- [ ] Add `get_device() -> str` helper for auto-detection
- [ ] Add `validate_config(config: AppConfig) -> list[str]` returning warnings

---

## Phase 1: Silero VAD

### 1.1 Create `engine/vad.py`
- [ ] Define `SpeechState` enum:
  ```python
  from enum import Enum, auto

  class SpeechState(Enum):
      SILENCE = auto()
      SPEAKING = auto()
      JUST_STARTED = auto()
      JUST_ENDED = auto()
  ```
- [ ] Define `VADResult` dataclass:
  ```python
  @dataclass(frozen=True)
  class VADResult:
      is_speech: bool
      confidence: float
      state: SpeechState
      speech_duration_ms: float
      silence_duration_ms: float
  ```
- [ ] Implement `VADEngine` class:
  - `__init__(self, config: VADConfig)` — store config, no model loading
  - `initialize(self) -> None` — load Silero via `torch.hub.load`
  - `process(self, audio_chunk: torch.Tensor) -> VADResult` — process 24kHz audio
  - `reset(self) -> None` — reset state between utterances
  - Internal: resample 24kHz → 16kHz for Silero (512 samples at 16kHz = 32ms)
  - Track `_is_speech: bool`, `_speech_start: float`, `_silence_start: float`
  - Thread-safe with `threading.RLock`

### 1.2 Remove legacy VAD
- [ ] Delete `vad_processor.py`
- [ ] Remove `VADState` from `models.py`
- [ ] Remove `calculate_rms()` from `utils.py`
- [ ] Delete `utils.py` if empty

### 1.3 Add prosodic turn detection (optional)
- [ ] Create `engine/turn_detector.py`
- [ ] Implement `TurnDetector` class with:
  - `is_turn_complete(audio: np.ndarray, sample_rate: int) -> tuple[bool, float]`
  - Pitch contour analysis (falling = complete)
  - Energy decay detection
  - Final pause detection

---

## Phase 2: Faster-Whisper STT

### 2.1 Create `engine/stt.py`
- [ ] Implement `SpeechToText` class:
  - `__init__(self, config: STTConfig)` — store config
  - `initialize(self) -> None` — load `faster_whisper.WhisperModel` + warmup
  - `transcribe(self, audio: torch.Tensor) -> str` — transcribe 24kHz audio
  - Internal resampler: `torchaudio.transforms.Resample(24000, 16000)`
  - Pre-create resampler in `initialize()` for reuse
  - Use `beam_size=1` (greedy), `vad_filter=True`
  - Performance tracking: `_total_transcriptions`, `_total_time`

### 2.2 Remove legacy transcriber
- [ ] Delete `transcriber.py`
- [ ] Remove `WhisperConfig` from `models.py`
- [ ] Update imports in `main.py`

---

## Phase 3: Ollama LLM

### 3.1 Create `engine/llm.py`
- [ ] Define `LLMResponse` dataclass:
  ```python
  @dataclass(frozen=True)
  class LLMResponse:
      text: str
      latency_ms: float
      tokens_generated: int
  ```
- [ ] Implement `LLMEngine` class:
  - `__init__(self, config: LLMConfig)` — store config, create `httpx.AsyncClient`
  - `initialize(self) -> None` — verify Ollama connection + model availability
  - `generate(self, messages: list[dict]) -> LLMResponse` — call Ollama API
  - `generate_stream(self, messages: list[dict]) -> AsyncIterator[str]` — streaming
  - Timeout handling via `httpx.Timeout`
  - Fallback responses for connection errors
  - Close client on shutdown via `async def close(self)`

### 3.2 Create `conversation/manager.py`
- [ ] Define `Speaker` enum:
  ```python
  class Speaker(Enum):
      USER = "user"
      ASSISTANT = "assistant"
  ```
- [ ] Define `Turn` dataclass:
  ```python
  @dataclass
  class Turn:
      speaker: Speaker
      text: str
      timestamp: float = field(default_factory=time.time)
      duration_ms: float = 0.0
  ```
- [ ] Define `ConversationState` enum:
  ```python
  class ConversationState(Enum):
      IDLE = auto()
      USER_SPEAKING = auto()
      ASSISTANT_THINKING = auto()
      ASSISTANT_SPEAKING = auto()
  ```
- [ ] Implement `ConversationManager` class:
  - `__init__(self, max_turns: int = 20)` — deque-based history
  - `user_started_speaking(self) -> None`
  - `user_stopped_speaking(self, transcript: str) -> Turn`
  - `assistant_started_speaking(self) -> None`
  - `assistant_stopped_speaking(self, text: str) -> Turn`
  - `get_context(self) -> list[dict]` — returns `[{"role": "...", "content": "..."}]`
  - `reset(self) -> None`
  - Property: `state: ConversationState`

### 3.3 System prompt
- [ ] Add default prompt to `LLMConfig.system_prompt`:
  ```
  You are a helpful conversational assistant.
  Respond naturally in 1-2 sentences.
  Use contractions and speak casually.
  ```

---

## Phase 4: WebSocket & Session Handling

### 4.1 Create `session.py` — the core coordinator
- [ ] Define `ResponseCallback` protocol:
  ```python
  from typing import Protocol

  class ResponseCallback(Protocol):
      async def __call__(self, message: dict) -> None: ...
  ```
- [ ] Implement `SessionHandler` class (one per WebSocket connection):
  ```python
  class SessionHandler:
      def __init__(self, config: AppConfig, send: ResponseCallback) -> None:
          self._config = config
          self._send = send  # WebSocket send function
          self._vad: VADEngine
          self._stt: SpeechToText
          self._llm: LLMEngine
          self._conversation: ConversationManager
          self._is_responding: bool = False
          self._interrupt_event: asyncio.Event

      async def initialize(self) -> None: ...
      async def handle_audio(self, audio: torch.Tensor) -> None: ...
      async def shutdown(self) -> None: ...
      def get_stats(self) -> dict: ...
  ```
- [ ] Define `SessionState` enum:
  ```python
  class SessionState(Enum):
      IDLE = auto()
      LISTENING = auto()
      THINKING = auto()
      RESPONDING = auto()
  ```
- [ ] `handle_audio()` flow:
  1. Feed audio to VAD
  2. If `JUST_ENDED` → call `self._send({"type": "transcription", "text": transcript})`
  3. If valid transcript → generate with LLM
  4. Call `self._send({"type": "response", "text": response_text})`
- [ ] Barge-in: if speech detected while `RESPONDING`, set `_interrupt_event`

### 4.2 Rewrite `main.py`
- [ ] Keep FastAPI app with CORS middleware
- [ ] Define send helper inside WebSocket handler:
  ```python
  @app.websocket("/ws")
  async def websocket_endpoint(websocket: WebSocket) -> None:
      await websocket.accept()

      async def send(message: dict) -> None:
          await websocket.send_json(message)

      handler = SessionHandler(config, send)
      await handler.initialize()
      try:
          while True:
              data = await websocket.receive_bytes()
              audio = torch.frombuffer(data, dtype=torch.float32)
              await handler.handle_audio(audio)
      except WebSocketDisconnect:
          pass
      finally:
          await handler.shutdown()
  ```
- [ ] Add `/health` and `/stats` endpoints

### 4.3 Protocol
- [ ] Client sends: binary `float32` audio (24kHz, mono)
- [ ] Server sends: JSON `{"type": "transcription", "text": "..."}`
- [ ] Server sends: JSON `{"type": "response", "text": "..."}`
- [ ] Add `{"type": "error", "message": "..."}` for failures

### 4.4 Echo cancellation
- [ ] Track `_assistant_stop_time: float` in `SessionHandler`
- [ ] Skip VAD processing for `echo_cooldown_ms` after assistant stops

---

## Phase 5: Hallucination Filter

### 5.1 Create `engine/filters.py`
- [ ] Implement `is_hallucination(text: str) -> bool`:
  ```python
  BLOCKED_PHRASES = frozenset([
      "thanks for watching", "please subscribe",
      "music", "applause", "laughter", "",
  ])
  ALLOWED_SHORT = frozenset([
      "hi", "hey", "yes", "no", "okay", "ok", "sure",
  ])
  ```
- [ ] Conservative: only exact matches, allow short valid responses

---

## Phase 6: Testing

### 6.1 Unit tests
- [ ] Test `VADEngine` with synthetic speech/silence
- [ ] Test `SpeechToText` with known audio files
- [ ] Test `LLMEngine` with mock Ollama responses
- [ ] Test `ConversationManager` state transitions
- [ ] Test `SessionHandler` end-to-end

### 6.2 Performance
- [ ] Profile latency bottlenecks
- [ ] Verify STT warmup reduces first-inference latency
- [ ] Test on CPU and GPU

---

## Implementation Order

| Step | Phase | Component | Est. Time |
|------|-------|-----------|-----------|
| 1 | 0 | Project structure + config | 1h |
| 2 | 1 | Silero VAD | 2h |
| 3 | 2 | Faster-Whisper STT | 1h |
| 4 | 3 | Ollama LLM + conversation | 2h |
| 5 | 4 | WebSocket + SessionHandler | 2h |
| 6 | 5 | Hallucination filter | 0.5h |
| 7 | 6 | Testing | 2h |
| **Total** | | | **~10.5h** |

---

## Dependencies

```txt
fastapi>=0.104.0
uvicorn>=0.24.0
websockets>=12.0
torch>=2.1.0
torchaudio>=2.1.0
numpy>=1.24.0
faster-whisper>=0.10.0
httpx>=0.25.0
```

---

## File Structure (Target)

```
t_v4_3_plan/
├── __init__.py
├── __main__.py              # Entry point
├── config.py                # Immutable config dataclasses
├── models.py                # Shared data models
├── session.py               # SessionHandler (core coordinator)
├── engine/
│   ├── __init__.py
│   ├── vad.py               # Silero VAD
│   ├── stt.py               # Faster-Whisper STT
│   ├── llm.py               # Ollama LLM client
│   └── filters.py           # Hallucination filter
├── conversation/
│   ├── __init__.py
│   └── manager.py           # Conversation state + history
├── requirements.txt
└── tests/
    ├── __init__.py
    ├── test_vad.py
    ├── test_stt.py
    ├── test_llm.py
    └── test_session.py
```

---

## Success Criteria

- [ ] VAD detects speech start/end with <50ms latency
- [ ] STT transcribes speech with <400ms latency
- [ ] LLM generates response with <500ms TTFT
- [ ] Total round-trip latency <1.2s (speech end → text response)
- [ ] Barge-in cancels ongoing generation within 100ms
- [ ] Echo cancellation prevents feedback loops
- [ ] Works on CPU (slower) and GPU (faster)
- [ ] All components configurable via `AppConfig`
- [ ] No hardcoded values outside config
- [ ] Type hints on all public methods
- [ ] No "pipeline" or external project names in code
