"""Tests for EchoCanceller."""

from __future__ import annotations

import time

import numpy as np
import torch
from config import EchoCancellerConfig
from core.echo_canceller import EchoCanceller


def _make_config(
    enabled: bool = True,
    buffer_ms: int = 1000,
    similarity_threshold: float = 0.6,
) -> EchoCancellerConfig:
    return EchoCancellerConfig(
        enabled=enabled,
        buffer_ms=buffer_ms,
        similarity_threshold=similarity_threshold,
    )


def _make_audio(rms: float, size: int = 768) -> torch.Tensor:
    """Create audio tensor with approximate target RMS."""
    audio = np.random.randn(size).astype(np.float32)
    audio = audio / np.sqrt(np.mean(audio**2)) * rms
    return torch.from_numpy(audio)


def _make_tts_bytes(rms: float, size: int = 768) -> bytes:
    """Create TTS audio bytes with approximate target RMS."""
    audio = np.random.randn(size).astype(np.float32)
    audio = audio / np.sqrt(np.mean(audio**2)) * rms
    return audio.tobytes()


class TestSilenceNotEcho:
    def test_silence_mic_returns_false(self):
        ec = EchoCanceller(_make_config())
        ec.store_tts_audio(_make_tts_bytes(0.5))
        mic = torch.zeros(768)
        assert ec.is_echo(mic) is False


class TestCorrelatedAudioIsEcho:
    def test_similar_rms_detected_as_echo(self):
        ec = EchoCanceller(_make_config(similarity_threshold=0.6))
        ec.store_tts_audio(_make_tts_bytes(0.5))
        mic = _make_audio(0.5)
        assert ec.is_echo(mic) is True

    def test_different_rms_not_echo(self):
        ec = EchoCanceller(_make_config(similarity_threshold=0.6))
        ec.store_tts_bytes = _make_tts_bytes(0.1)
        ec.store_tts_audio(_make_tts_bytes(0.1))
        mic = _make_audio(0.9)
        assert ec.is_echo(mic) is False


class TestBufferWindowExpiry:
    def test_old_buffer_entries_ignored(self):
        ec = EchoCanceller(_make_config(buffer_ms=100))
        ec.store_tts_audio(_make_tts_bytes(0.5))
        # Manually age the buffer entry
        ec._buffer[0] = (ec._buffer[0][0], time.time() - 1.0)
        mic = _make_audio(0.5)
        assert ec.is_echo(mic) is False


class TestDisabledEchoCanceller:
    def test_disabled_returns_false(self):
        ec = EchoCanceller(_make_config(enabled=False))
        ec.store_tts_audio(_make_tts_bytes(0.5))
        mic = _make_audio(0.5)
        assert ec.is_echo(mic) is False


class TestClearBuffer:
    def test_clear_removes_buffer(self):
        ec = EchoCanceller(_make_config())
        ec.store_tts_audio(_make_tts_bytes(0.5))
        assert len(ec._buffer) == 1
        ec.clear()
        assert len(ec._buffer) == 0

    def test_after_clear_not_echo(self):
        ec = EchoCanceller(_make_config())
        ec.store_tts_audio(_make_tts_bytes(0.5))
        ec.clear()
        mic = _make_audio(0.5)
        assert ec.is_echo(mic) is False


class TestEmptyBuffer:
    def test_empty_buffer_returns_false(self):
        ec = EchoCanceller(_make_config())
        mic = _make_audio(0.5)
        assert ec.is_echo(mic) is False
