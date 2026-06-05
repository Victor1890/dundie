from pydantic_settings import BaseSettings


class AppConfig(BaseSettings):
    sample_rate: int = 16000

    rms_threshold: float = 800

    max_phrase_chunks: int = 150

    min_silence_chunks: int = 5

    pre_roll_chunks: int = 3

    whisper_model: str = "base"

    whisper_device: str = "cpu"

    whisper_compute_type: str = "int8"

    host: str = "0.0.0.0"

    port: int = 4000

    model_config = {"env_prefix": "WHISPER_"}


config = AppConfig()
