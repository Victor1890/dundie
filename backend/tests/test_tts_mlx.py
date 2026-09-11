"""Unit tests for MLX TTS adapter (mocked, no GPU/MLX needed)."""

from __future__ import annotations

import asyncio
import sys
from unittest.mock import MagicMock

import numpy as np
import pytest


class FakeMLXResult:
    """Fake result from mlx_audio model.generate_custom_voice()."""

    def __init__(self, audio: np.ndarray):
        self.audio = audio


class FakeMLXModel:
    """Fake mlx_audio TTS model."""

    def __init__(self):
        self.sample_rate = 24000

    def generate_custom_voice(self, text: str, speaker: str, language: str):
        audio = np.random.randn(24000).astype(np.float32) * 0.5
        yield FakeMLXResult(audio)


@pytest.fixture(autouse=True)
def mock_mlx_audio():
    """Mock mlx_audio imports so tests run without MLX installed."""
    mock_tts_utils = MagicMock()
    mock_tts_utils.load_model.return_value = FakeMLXModel()

    mock_mlx_audio = MagicMock()
    mock_mlx_audio.tts.utils = mock_tts_utils

    sys.modules["mlx_audio"] = mock_mlx_audio
    sys.modules["mlx_audio.tts"] = mock_mlx_audio.tts
    sys.modules["mlx_audio.tts.utils"] = mock_tts_utils
    yield
    sys.modules.pop("mlx_audio", None)
    sys.modules.pop("mlx_audio.tts", None)
    sys.modules.pop("mlx_audio.tts.utils", None)


def _make_config(**overrides):
    from config import TTSConfig
    defaults = dict(
        sample_rate=24000,
        max_audio_length_ms=8000,
        temperature=0.8,
        top_k=50,
        model_id="test-model",
        language="English",
        speaker="Serena",
        chunk_size=8,
        backend="mlx",
    )
    defaults.update(overrides)
    return TTSConfig(**defaults)


def test_mlx_tts_satisfies_protocol():
    from core.protocols import TTSEngine
    from core.tts_mlx import MLXTextToSpeech

    tts = MLXTextToSpeech(_make_config())
    assert isinstance(tts, TTSEngine)


def test_mlx_tts_synthesize():
    from core.tts_mlx import MLXTextToSpeech

    tts = MLXTextToSpeech(_make_config())
    result = tts.synthesize("Hello world")

    assert isinstance(result.audio, np.ndarray)
    assert result.sample_rate == 24000
    assert result.duration_ms > 0
    assert result.latency_ms > 0


def test_mlx_tts_synthesize_stream():
    from core.tts_mlx import MLXTextToSpeech

    tts = MLXTextToSpeech(_make_config())

    async def _collect():
        chunks = []
        async for chunk in tts.synthesize_stream("Hello world"):
            chunks.append(chunk)
        return chunks

    chunks = asyncio.run(_collect())
    assert len(chunks) > 0
    assert all(isinstance(c, bytes) for c in chunks)


def test_mlx_tts_close():
    from core.tts_mlx import MLXTextToSpeech

    tts = MLXTextToSpeech(_make_config())

    async def _close():
        await tts.close()

    asyncio.run(_close())
    assert tts._model is None
