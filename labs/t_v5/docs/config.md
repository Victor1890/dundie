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
├── SileroVADConfig      neural VAD settings (when vad_type="silero")
├── RMSVADConfig         energy VAD settings (when vad_type="rms")
├── LLMConfig            language model settings
└── LatencyConfig        performance targets
```

## AppConfig

Root config — compose all sub-configs here.

```python
@dataclass(frozen=True)
class AppConfig:
    vad_type: Literal["rms", "silero"] = "silero"
    audio: AudioConfig = field(default_factory=AudioConfig)
    stt: STTConfig = field(default_factory=STTConfig)
    vad: Union[SileroVADConfig, RMSVADConfig] = field(default_factory=RMSVADConfig)
    llm: LLMConfig = field(default_factory=LLMConfig)
    latency: LatencyConfig = field(default_factory=LatencyConfig)
    host: str = "0.0.0.0"
    port: int = 4000
```

## AudioConfig

```python
@dataclass(frozen=True)
class AudioConfig:
    sample_rate: int = 24000   # Browser capture rate
    channels: int = 1          # Mono
    dtype: str = "float32"     # Float32 PCM
```

## SileroVADConfig

Used when `vad_type="silero"` (default).

```python
@dataclass(frozen=True)
class SileroVADConfig:
    threshold: float = 0.65        # Speech probability [0, 1]
    min_speech_ms: int = 100       # Min speech to confirm start
    min_silence_ms: int = 400      # Min silence to confirm end
    echo_cooldown_ms: int = 500    # Post-response silence window
    pre_roll_chunks: int = 3       # Chunks captured before speech
```

## RMSVADConfig

Used when `vad_type="rms"`.

```python
@dataclass(frozen=True)
class RMSVADConfig:
    threshold: float = 800            # RMS energy threshold
    max_phrase_chunks: int = 150      # Max phrase length
    min_silence_chunks: int = 5       # Silence chunks to confirm end
    pre_roll_chunks: int = 3          # Pre-roll buffer size
    sample_rate: int = 16000          # Internal processing rate
    echo_cooldown_ms: int = 150       # Post-response silence window
```

## STTConfig

```python
@dataclass(frozen=True)
class STTConfig:
    model_size: str = "large-v3-turbo"
    device: str = "cuda"          # "cuda" or "cpu"
    language: str = "en"
    beam_size: int = 1            # Greedy decoding (fastest)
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
    timeout_s: float = 3600.0     # 1 hour
```

## LatencyConfig

Performance targets for monitoring.

```python
@dataclass(frozen=True)
class LatencyConfig:
    vad_ms: int = 50
    stt_ms: int = 400
    llm_ms: int = 300
    total_ms: int = 800
```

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
