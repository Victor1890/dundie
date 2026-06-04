from pydantic_settings import BaseSettings


class AppConfig(BaseSettings):
    sample_rate: int = 16000
    max_phrase_chunks: int = 10000
    min_silence_chunks: int = 10
    pre_roll_chunks: int = 3
    vad_mode: int = 3
    frame_ms: int = 30

    whisper_model: str = "base"
    whisper_device: str = "cpu"
    whisper_compute_type: str = "int8"

    host: str = "0.0.0.0"
    port: int = 4000

    model_config = {"env_prefix": "WHISPER_"}


config = AppConfig()
