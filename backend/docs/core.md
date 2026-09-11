# Core Modules

**Directory:** `core/`

All core processing lives here. Each module is independent and composable.

## Module Overview

| Module | File | Purpose |
|---|---|---|
| VAD (Silero) | `core/silero_vad.py` | Neural network voice detection |
| STT | `core/stt.py` | Speech-to-text transcription |
| LLM | `core/llm.py` | Language model client |
| Grammar | `core/grammar.py` | Grammar analysis for learner feedback |
| Conversation | `core/conversation.py` | Turn history + state |

---

## VAD — Voice Activity Detection

Two implementations with identical interfaces.

### Shared Types

#### SpeechState

```python
class SpeechState(Enum):
    SILENCE = auto()  # No speech
    SPEAKING = auto()  # Speech in progress
    JUST_STARTED = auto()  # Speech began (fire once)
    JUST_ENDED = auto()  # Speech ended (fire once)
```

#### VADResult

```python
@dataclass(frozen=True)
class VADResult:
    is_speech: bool  # Current chunk has speech
    confidence: float  # RMS value or probability
    state: SpeechState  # State machine state
    speech_duration_ms: float  # Current speech length
    silence_duration_ms: float  # Current silence length
    audio_chunk: torch.Tensor | None  # Complete phrase (on JUST_ENDED)
    is_complete: bool  # Phrase finalized
```

### RMS VAD (`core/vad.py`)

Stateless energy detection. Fast, no model loading.

```python
class VADEngine:
    def __init__(self, config: RMSVADConfig) -> None
    def process(self, audio_chunk: torch.Tensor) -> VADResult
    def reset(self) -> None
    @property
    def stats(self) -> dict
```

**How it works:**

1. Convert float32 audio → int16 bytes
2. Calculate RMS: `sqrt(mean(samples²))`
3. Compare against threshold (default: 800)
4. State machine: `WAITING` → `RECORDING` → `WAITING`

**Phrase completes when:**
- Silence exceeds `min_silence_chunks` (5 chunks ≈ 160ms)
- Phrase exceeds `max_phrase_chunks` (150 chunks ≈ 4.8s)

```
$ python test/test_vad.py

Loaded: recordings/voice_avatar_session_id.wav
  Sample rate: 16000 Hz | Duration: 12.50s
  Resampled to 24000 Hz

[ 0.32s] SPEECH START (RMS: 1247)
[ 2.31s] SPEECH END   (RMS: 623)
  Phrase: 48,000 samples (2.0s)
[ 4.10s] SPEECH START (RMS: 1089)
[ 5.87s] SPEECH END   (RMS: 534)
  Phrase: 42,432 samples (1.77s)
```

### Silero VAD (`core/silero_vad.py`)

Neural network detection. More accurate, slightly slower.

```python
class VADEngine:
    def __init__(self, config: SileroVADConfig) -> None
    def process(self, audio_chunk: torch.Tensor) -> VADResult
    def reset(self) -> None
    @property
    def stats(self) -> dict
```

**How it works:**

1. Resample 24kHz → 16kHz (Silero's native rate)
2. Accumulate into 512-sample windows (32ms)
3. Run Silero model → speech probability [0, 1]
4. Compare against threshold (default: 0.65)

**Phrase completes when all three gates pass:**

1. **Duration gate:** Phrase ≥ 200ms
2. **Amplitude gate:** Max amplitude ≥ 0.01
3. **Silence gate:** `min_silence_ms` consecutive silent chunks

```
$ python test/test_vad.py

Loaded: recordings/voice_avatar_session_id.wav
  Sample rate: 16000 Hz | Duration: 12.50s
  Resampled to 24000 Hz

[ 0.29s] SPEECH START (prob: 0.82)
[ 2.28s] SPEECH END   (prob: 0.12)
  Phrase: 47,808 samples (1.99s)
[ 4.05s] SPEECH START (prob: 0.78)
[ 5.84s] SPEECH END   (prob: 0.09)
  Phrase: 42,048 samples (1.75s)
```

### RMS vs Silero Comparison

```
$ python test/test_vad_compare.py

══════════════════════════════════════════════════════════════════════
VAD COMPARISON: RMS vs Silero (fixed)
══════════════════════════════════════════════════════════════════════

  RMS VAD
                               Phrases    START     END     Time      Mem
                                    5        5       5   342.1ms   12.3KB

  Chunk latency (ms)         avg=0.34 p50=0.31 p95=0.52 max=1.87

  Silero (fixed)
                               Phrases    START     END     Time      Mem
                                    5        5       5   891.4ms   45.6KB

  Chunk latency (ms)         avg=0.95 p50=0.89 p95=1.23 max=3.41

══════════════════════════════════════════════════════════════════════
VERDICT
══════════════════════════════════════════════════════════════════════
  Detection:
    RMS:              5 phrases, 5 START, 5 END
    Silero (fixed):   5 phrases, 5 START, 5 END
  Speed:
    RMS:              342.1ms (baseline)
    Silero (fixed):   891.4ms (2.6x)
  Memory:
    RMS:              12.3 KB
    Silero (fixed):   45.6 KB
  Dependencies:
    RMS:              numpy only
    Silero (fixed):   torch + silero model + torchaudio
```

---

## STT — Speech-to-Text

**File:** `core/stt.py`

Faster-Whisper based transcription.

```python
class SpeechToText:
    def __init__(self, config: STTConfig) -> None
    def transcribe(self, audio: torch.Tensor) -> TranscriptionResult
```

### TranscriptionResult

```python
@dataclass(frozen=True)
class TranscriptionResult:
    text: str  # Transcribed text
    language: str  # Detected language
    confidence: float  # Language probability [0, 1]
    duration_ms: float  # Processing time
    audio_duration_ms: float  # Original audio length
```

### How it works

1. Validate format (float32 mono)
2. Resample 24kHz → 16kHz (torchaudio)
3. Convert to numpy
4. Run `model.transcribe()` with beam_size=1
5. Join segment texts

```
$ python test/test_stt.py

Loaded: recordings/voice_avatar_session_id.wav
  Sample rate: 16000 Hz
  Duration: 12.50s

Resampled to 24kHz: 300000 samples (12.50s)

Transcription result:
  Text:       "Hello, how are you doing today?"
  Language:   en
  Confidence: 0.9842
  Device:     cuda
  STT time:   187ms
  Audio dur:  2000ms
  RTF:        0.09x
```

---

## LLM — Language Model Client

**File:** `core/llm.py`

OpenAI-compatible client with streaming support.

```python
class LLMEngine:
    def __init__(self, config: LLMConfig) -> None
    async def generate(
        self,
        messages: list[ConversationTurn],
        system_prompt: str | None = None,
    ) -> LLMResponse
    async def generate_stream(
        self,
        messages: list[ConversationTurn],
        system_prompt: str | None = None,
    ) -> AsyncIterator[str]
    async def close(self) -> None
```

### LLMResponse

```python
@dataclass(frozen=True)
class LLMResponse:
    text: str  # Generated response
    latency_ms: float  # Total time
    tokens_generated: int  # Token count
    model: str  # Model used
```

### How it works

- Uses `httpx.AsyncClient` for non-blocking calls
- Posts to `/v1/chat/completions` (OpenAI format)
- Streaming: parses SSE lines, yields text chunks
- Graceful errors: returns fallback text on timeout/failure

```
$ python test/test_llm.py

--- generate() ---
  Text:     "The weather today is sunny with a high of 75°F."
  Latency:  312ms
  Tokens:   12
  Model:    google/gemma-4-e2b

--- generate_stream() ---
  Full:  "Once upon a time, there was a curious cat who loved to explore."
```

### API Compatibility

Works with any OpenAI-format API:

| Provider | base_url |
|---|---|
| LM Studio | `http://localhost:1234` |
| Ollama | `http://localhost:11434` |
| OpenAI | `https://api.openai.com` |
| vLLM | `http://localhost:8000` |

---

## Grammar Analyzer

**File:** `core/grammar.py`

Analyzes user speech for grammar corrections and vocabulary suggestions. Uses the same OpenAI-compatible LLM endpoint with a dedicated grammar prompt.

```python
class GrammarAnalyzer:
    def __init__(self, grammar_config: GrammarConfig, llm_config: LLMConfig) -> None
    async def analyze(self, text: str) -> GrammarInsight
    async def close(self) -> None
```

### GrammarInsight

```python
class GrammarInsight(BaseModel):
    type: Literal["grammar_insight"] = "grammar_insight"
    original: str        # What the user said
    corrected: str       # Corrected version
    suggestions: list[GrammarSuggestion]
    latency_ms: float
```

### GrammarSuggestion

```python
class GrammarSuggestion(BaseModel):
    type: Literal["correction", "vocabulary", "tip"]
    original: str        # Wrong part
    replacement: str     # Right part
    explanation: str     # Why
```

### How it works

1. Receives user text after STT completes
2. Sends to LLM with grammar-focused system prompt (streaming)
3. Parses JSON response into `GrammarInsight`
4. Sent to client as `grammar_insight` WebSocket message

Runs **non-blocking** via `asyncio.create_task` in the pipeline — does not delay the main LLM response. Falls back to empty suggestions on timeout or parse errors.

### Config

```python
GrammarConfig(
    enabled=True,       # Toggle via GRAMMAR_ENABLED env var
    model_id="",        # Empty = reuse LLMConfig.model_id
    temperature=0.3,    # Lower = more deterministic
    timeout_s=30.0,     # Per-request timeout
)
```

---

## Conversation Manager

**File:** `core/conversation.py`

Manages turn history and state transitions.

```python
class ConversationManager:
    def __init__(self, max_turns: int = 20) -> None
    def user_started_speaking(self) -> None
    def user_stopped_speaking(self, transcript: str) -> Turn
    def assistant_started_speaking(self) -> None
    def assistant_stopped_speaking(self, text: str) -> Turn
    def get_context(self) -> list[ConversationTurn]
    def reset(self) -> None
```

### State Machine

```
IDLE ──────────user_started_speaking()──────────▶ USER_SPEAKING
USER_SPEAKING ──user_stopped_speaking()─────────▶ ASSISTANT_THINKING
ASSISTANT_THINKING ──assistant_started_speaking()▶ ASSISTANT_SPEAKING
ASSISTANT_SPEAKING ──assistant_stopped_speaking()▶ IDLE
```

### Key Design

- **deque-based history** — bounded FIFO, drops oldest when full
- **get_context()** — converts history to `[ConversationTurn(role, content)]` for LLM
- **Turn tracking** — each turn records speaker, text, timestamp, duration
