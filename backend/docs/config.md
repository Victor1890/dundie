# Configuration

**File:** `config.py`

All configuration uses **frozen dataclasses**. Change values in code, not at runtime.

## Why Frozen Dataclasses?

- Immutable — no accidental mutations
- Thread-safe by design
- Hashable — can be used as dict keys
- No Pydantic dependency

## Config Hierarchy

```
AppConfig
├── AudioConfig          audio capture settings
├── STTConfig            speech-to-text settings
├── SileroVADConfig      neural VAD settings
├── EchoCancellerConfig  echo cancellation settings
├── FilterConfig         hallucination filter settings
├── LLMConfig            language model settings
├── GrammarConfig        grammar analysis settings
├── TTSConfig            text-to-speech settings
└── LatencyConfig        performance targets
```

## AppConfig

Root config — compose all sub-configs here.

```python
@dataclass(frozen=True)
class AppConfig:
    audio: AudioConfig = field(default_factory=AudioConfig)
    stt: STTConfig = field(default_factory=STTConfig)
    vad: SileroVADConfig = field(default_factory=SileroVADConfig)
    llm: LLMConfig = field(default_factory=LLMConfig)
    tts: TTSConfig = field(default_factory=TTSConfig)
    echo: EchoCancellerConfig = field(default_factory=EchoCancellerConfig)
    filter: FilterConfig = field(default_factory=FilterConfig)
    grammar: GrammarConfig = field(default_factory=GrammarConfig)
    latency: LatencyConfig = field(default_factory=LatencyConfig)
    host: str = "0.0.0.0"
    port: int = 4000
    cors_origins: list[str] = field(default_factory=lambda: ["*"])
    db_path: str = "dundie.db"
    reconnect_grace_period_s: float = 30.0
```

## AudioConfig

```python
@dataclass(frozen=True)
class AudioConfig:
    sample_rate: int = 24000  # Browser capture rate
    channels: int = 1  # Mono
    dtype: str = "float32"  # Float32 PCM
```

## SileroVADConfig

Used when `vad_type="silero"` (default).

```python
@dataclass(frozen=True)
class SileroVADConfig:
    threshold: float = 0.65  # Speech probability [0, 1]
    min_speech_ms: int = 100  # Min speech to confirm start
    min_silence_ms: int = 400  # Min silence to confirm end
    echo_cooldown_ms: int = 500  # Post-response silence window
    pre_roll_chunks: int = 3  # Chunks captured before speech
```

## EchoCancellerConfig

```python
@dataclass(frozen=True)
class EchoCancellerConfig:
    buffer_ms: int = 1000  # TTS reference buffer window
    similarity_threshold: float = 0.6  # RMS-ratio above which audio is echo
    enabled: bool = True  # Toggle echo cancellation
```

## FilterConfig

```python
@dataclass(frozen=True)
class FilterConfig:
    min_confidence: float = 0.3  # Drop STT output below this confidence
    max_repetition: int = 3  # Max identical recent transcriptions before dropping
    enabled: bool = True  # Toggle the filter
```

## STTConfig

```python
@dataclass(frozen=True)
class STTConfig:
    model_size: str = "large-v3-turbo"
    device: str = "cuda"  # "cuda" or "cpu"
    language: str = "en"
    beam_size: int = 1  # Greedy decoding (fastest)
```

Auto-detects `compute_type`:
- `"float16"` on CUDA
- `"int8"` on CPU

## LLMConfig

```python
@dataclass(frozen=True)
class LLMConfig:
    provider: str = "openai"
    model_id: str = "google/gemma-4-e2b"
    base_url: str = "http://localhost:1234"
    api_key: str = "lm-studio-api-key"
    temperature: float = 0.8
    timeout_s: float = 3600.0  # 1 hour
```

## LatencyConfig

Performance targets for monitoring.

```python
@dataclass(frozen=True)
class LatencyConfig:
    vad_ms: int = 50
    stt_ms: int = 400
    llm_ms: int = 300
    tts_ms: int = 300
    total_ms: int = 1000
```

## GrammarConfig

Grammar analysis settings. Uses the same LLM endpoint as the main pipeline.

```python
@dataclass(frozen=True)
class GrammarConfig:
    enabled: bool = True  # Toggle grammar analysis
    model_id: str = ""  # Empty = reuse LLMConfig.model_id
    temperature: float = 0.3  # Lower = more deterministic corrections
    timeout_s: float = 30.0  # Per-request timeout
    system_prompt: str = field(default_factory=_read_grammar_prompt)
```

Env vars: `GRAMMAR_ENABLED`, `GRAMMAR_MODEL_ID`.

## Helper Functions

### get_device()

```python
def get_device() -> str:
    # Returns "cuda" if torch.cuda.is_available(), else "cpu"
```

### validate_config()

```python
def validate_config(config: AppConfig) -> list[str]:
    # Returns warning strings:
    # - "CUDA unavailable, STT will use CPU (slower)"
    # - "torch not installed, STT will use CPU"
    # - "LLM timeout must be positive"
```
