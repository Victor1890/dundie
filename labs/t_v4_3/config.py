from pydantic_settings import BaseSettings


class AppConfig(BaseSettings):
    sample_rate: int = 24000
    """Audio sample rate in Hz (Mimi native rate)."""

    vad_sample_rate: int = 16000
    """Resampled rate for WebRTC VAD (requires 8/16/32/48 kHz)."""

    max_phrase_chunks: int = 10000
    """Maximum number of chunks per phrase."""

    min_silence_chunks: int = 10
    """Minimum number of silent chunks to consider end of phrase."""

    rms_threshold: float = 800
    """RMS threshold for detecting speech."""

    pre_roll_chunks: int = 3
    """Number of chunks to include before speech starts."""

    vad_mode: int = 3
    """VAD mode (0-3) for aggressiveness."""

    frame_ms: int = 30
    """Frame duration in milliseconds."""

    mimi_device: str = "cpu"
    """Device to run Mimi model on (e.g. cpu, cuda)."""

    mimi_num_codebooks: int = 32
    """Number of codebooks for Mimi encoding."""

    mimi_frame_duration_ms: int = 80
    """Mimi frame duration in milliseconds (12.5 Hz clock)."""

    samples_per_frame: int = 1920
    """Computed: sample_rate * frame_duration_ms / 1000 = 24000 * 0.080."""

    whisper_model: str = "base"
    """Whisper model name (e.g. tiny, base, small, medium, large)."""

    whisper_device: str = "cpu"
    """Device to run Whisper model on (e.g. cpu, cuda)."""

    whisper_compute_type: str = "int8"
    """Compute type for Whisper model (e.g. int8, float16, float32)."""

    host: str = "0.0.0.0"
    """Host for the server."""

    port: int = 4000
    """Port for the server."""

    model_config = {"env_prefix": "WHISPER_"}
    """Model configuration for environment variables."""


config = AppConfig()
