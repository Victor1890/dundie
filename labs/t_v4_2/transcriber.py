import numpy as np
from faster_whisper import WhisperModel

from models import WhisperConfig
from interfaces import ITranscriber


class WhisperTranscriber(ITranscriber):
    """Loads a Whisper model and transcribes PCM audio phrases."""

    def __init__(self, whisper_config: WhisperConfig) -> None:
        self._cfg = whisper_config
        print(
            f"Loading Whisper model '{whisper_config.model_name}' "
            f"on {whisper_config.device} ({whisper_config.compute_type})…"
        )
        self._model = WhisperModel(
            whisper_config.model_name,
            device=whisper_config.device,
            compute_type=whisper_config.compute_type,
        )
        print("Whisper loaded.")

    def transcribe(self, audio_bytes: bytes) -> str:
        audio = np.frombuffer(audio_bytes, dtype=np.int16).astype(
            np.float32) / 32768.0

        segments, _ = self._model.transcribe(
            audio,
            language=self._cfg.language,
            beam_size=self._cfg.beam_size,
            temperature=self._cfg.temperature,
            without_timestamps=self._cfg.without_timestamps,
            condition_on_previous_text=self._cfg.condition_on_previous_text,
            vad_filter=self._cfg.vad_filter,
        )

        return " ".join(seg.text for seg in segments).strip()
