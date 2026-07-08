"""Unit tests for Pipeline with mocked engines."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import torch

from config import AppConfig
from engine.protocols import SpeechState, TranscriptionResult, VADResult
from errors import ErrorCode
from models import (
    ChunkResponse,
    ErrorMessage,
    FullResponse,
    FullTranscription,
    Interrupted,
    PartialTranscription,
)
from pipeline import SessionState


def _make_vad_result(
    state: SpeechState,
    audio_chunk: torch.Tensor | None = None,
    confidence: float = 0.9,
) -> VADResult:
    return VADResult(
        is_speech=state in (SpeechState.SPEAKING, SpeechState.JUST_STARTED),
        confidence=confidence,
        state=state,
        speech_duration_ms=0.0,
        silence_duration_ms=0.0,
        audio_chunk=audio_chunk,
    )


def _make_stt_result(text: str = "hello", confidence: float = 0.95) -> TranscriptionResult:
    return TranscriptionResult(text=text, confidence=confidence, duration_ms=100.0)


class FakeVAD:
    def __init__(self) -> None:
        self._call_count = 0
        self._results: list[VADResult] = []

    def configure(self, results: list[VADResult]) -> None:
        self._results = results
        self._call_count = 0

    def process(self, audio_chunk: torch.Tensor) -> VADResult:
        if self._call_count < len(self._results):
            result = self._results[self._call_count]
        else:
            result = _make_vad_result(SpeechState.SILENCE)
        self._call_count += 1
        return result

    def get_accumulated_audio(self) -> torch.Tensor | None:
        return None

    def reset(self) -> None:
        self._call_count = 0


class FakeSTT:
    def __init__(self) -> None:
        self._full_result = _make_stt_result()
        self._partial_result = _make_stt_result("partial")

    def transcribe(self, audio: torch.Tensor) -> TranscriptionResult:
        return self._full_result

    def transcribe_partial(self, audio: torch.Tensor) -> TranscriptionResult:
        return self._partial_result


class FakeLLM:
    def __init__(self, chunks: list[str] | None = None) -> None:
        self._chunks = chunks or ["Hello", " world"]
        self._closed = False

    async def generate_stream(
        self, messages: list, system_prompt: str | None = None
    ) -> AsyncIterator[str]:
        for chunk in self._chunks:
            yield chunk

    async def close(self) -> None:
        self._closed = True


class FakeTTS:
    def __init__(self) -> None:
        self._closed = False

    async def synthesize_stream(
        self, text: str, chunk_size: int | None = None
    ) -> AsyncIterator[bytes]:
        yield b"\x00\x00\x00\x00"

    async def close(self) -> None:
        self._closed = True


class FakeEchoCanceller:
    def __init__(self) -> None:
        self._cleared = False

    def is_echo(self, mic_audio: torch.Tensor) -> bool:
        return False

    def store_tts_audio(self, chunk: bytes) -> None:
        pass

    def clear(self) -> None:
        self._cleared = True


@pytest.fixture
def config() -> AppConfig:
    return AppConfig()


@pytest.fixture
def messages() -> list[dict]:
    return []


@pytest.fixture
def audio_chunks() -> list[bytes]:
    return []


@pytest.fixture
def on_message(messages: list[dict]) -> MagicMock:
    async def _send(message: dict) -> None:
        messages.append(message)

    return MagicMock(side_effect=_send)


@pytest.fixture
def on_audio(audio_chunks: list[bytes]) -> MagicMock:
    async def _send(data: bytes) -> None:
        audio_chunks.append(data)

    return MagicMock(side_effect=_send)


def _build_pipeline(
    config: AppConfig,
    on_message: MagicMock,
    on_audio: MagicMock,
    *,
    vad: FakeVAD | None = None,
    stt: FakeSTT | None = None,
    llm: FakeLLM | None = None,
    tts: FakeTTS | None = None,
    echo: FakeEchoCanceller | None = None,
):
    """Build a Pipeline with fakes patched in."""
    from pipeline import Pipeline

    fake_vad = vad or FakeVAD()
    fake_stt = stt or FakeSTT()
    fake_llm = llm or FakeLLM()
    fake_tts = tts or FakeTTS()
    fake_echo = echo or FakeEchoCanceller()

    with (
        patch("pipeline.SileroVADEngine", return_value=fake_vad),
        patch("pipeline.SpeechToText", return_value=fake_stt),
        patch("pipeline.LLMEngine", return_value=fake_llm),
        patch("pipeline.TextToSpeech", return_value=fake_tts),
        patch("pipeline.EchoCanceller", return_value=fake_echo),
    ):
        p = Pipeline(config, on_message, on_audio)

    p._vad = fake_vad
    p._stt = fake_stt
    p._llm = fake_llm
    p._tts = fake_tts
    p._echo = fake_echo
    return p


class TestPipelineState:
    def test_initial_state_is_idle(self, config, on_message, on_audio):
        p = _build_pipeline(config, on_message, on_audio)
        assert p.state == SessionState.IDLE

    def test_state_transitions_to_listening(self, config, on_message, on_audio):
        p = _build_pipeline(config, on_message, on_audio)
        p._vad.configure([_make_vad_result(SpeechState.JUST_STARTED)])
        asyncio.get_event_loop().run_until_complete(
            p.process_audio(torch.zeros(768))
        )
        assert p.state == SessionState.LISTENING


class TestFullTranscriptionMessage:
    def test_full_transcription_uses_model(self, config, messages, on_message, on_audio):
        stt = FakeSTT()
        stt._full_result = _make_stt_result("test transcription", 0.88)
        p = _build_pipeline(config, on_message, on_audio, stt=stt)
        p._vad.configure([_make_vad_result(SpeechState.JUST_ENDED, torch.ones(768))])

        asyncio.get_event_loop().run_until_complete(
            p.process_audio(torch.ones(768))
        )

        assert len(messages) >= 1
        full_tx = messages[0]
        expected = FullTranscription(text="test transcription", confidence=0.88).model_dump()
        assert full_tx == expected


class TestPartialTranscriptionMessage:
    def test_partial_transcription_uses_model(self, config, messages, on_message, on_audio):
        stt = FakeSTT()
        stt._partial_result = _make_stt_result("partial text", 0.7)
        vad = FakeVAD()
        vad.configure([_make_vad_result(SpeechState.SPEAKING)])
        p = _build_pipeline(config, on_message, on_audio, vad=vad, stt=stt)
        p._last_partial_time = 0  # allow immediate partial
        p._config.stt.enable_partial = True

        asyncio.get_event_loop().run_until_complete(
            p.process_audio(torch.ones(768))
        )

        partial_msgs = [m for m in messages if m["type"] == "partial_transcription"]
        assert len(partial_msgs) == 1
        expected = PartialTranscription(text="partial text", confidence=0.7).model_dump()
        assert partial_msgs[0] == expected


class TestChunkResponseMessage:
    def test_chunk_response_uses_model(self, config, messages, on_message, on_audio):
        llm = FakeLLM(chunks=["Hi", " there"])
        p = _build_pipeline(config, on_message, on_audio, llm=llm)
        p._vad.configure([_make_vad_result(SpeechState.JUST_ENDED, torch.ones(768))])

        asyncio.get_event_loop().run_until_complete(
            p.process_audio(torch.ones(768))
        )

        chunks = [m for m in messages if m["type"] == "chunk_response"]
        assert len(chunks) == 2
        for c in chunks:
            expected = ChunkResponse.model_validate(c)
            assert c == expected.model_dump()


class TestFullResponseMessage:
    def test_full_response_uses_model(self, config, messages, on_message, on_audio):
        llm = FakeLLM(chunks=["test"])
        p = _build_pipeline(config, on_message, on_audio, llm=llm)
        p._vad.configure([_make_vad_result(SpeechState.JUST_ENDED, torch.ones(768))])

        asyncio.get_event_loop().run_until_complete(
            p.process_audio(torch.ones(768))
        )

        full = [m for m in messages if m["type"] == "full_response"]
        assert len(full) == 1
        validated = FullResponse.model_validate(full[0])
        assert validated.text == "test"
        assert validated.done is True
        assert validated.latency_ms >= 0


class TestInterruptMessage:
    def test_interrupt_sends_model(self, config, messages, on_message, on_audio):
        p = _build_pipeline(config, on_message, on_audio)
        p._is_responding = True

        asyncio.get_event_loop().run_until_complete(p.interrupt())

        assert len(messages) == 1
        assert messages[0] == Interrupted().model_dump()

    def test_interrupt_noop_when_idle(self, config, messages, on_message, on_audio):
        p = _build_pipeline(config, on_message, on_audio)
        asyncio.get_event_loop().run_until_complete(p.interrupt())
        assert len(messages) == 0


class TestEchoCancellation:
    def test_echo_skipped(self, config, messages, on_message, on_audio):
        echo = FakeEchoCanceller()
        echo.is_echo = lambda audio: True  # type: ignore[assignment]
        p = _build_pipeline(config, on_message, on_audio, echo=echo)
        asyncio.get_event_loop().run_until_complete(
            p.process_audio(torch.ones(768))
        )
        assert len(messages) == 0


class TestShutdown:
    def test_shutdown_closes_engines(self, config, on_message, on_audio):
        llm = FakeLLM()
        tts = FakeTTS()
        p = _build_pipeline(config, on_message, on_audio, llm=llm, tts=tts)
        asyncio.get_event_loop().run_until_complete(p.shutdown())
        assert llm._closed is True
        assert tts._closed is True

    def test_shutdown_clears_echo(self, config, on_message, on_audio):
        echo = FakeEchoCanceller()
        p = _build_pipeline(config, on_message, on_audio, echo=echo)
        asyncio.get_event_loop().run_until_complete(p.shutdown())
        assert echo._cleared is True


class TestSessionHandlerDelegation:
    def test_handle_audio_delegates_to_pipeline(self, config, on_message, on_audio):
        from session import SessionHandler

        with (
            patch("session.build_pipeline") as mock_build,
            patch("pipeline.SileroVADEngine"),
            patch("pipeline.SpeechToText"),
            patch("pipeline.LLMEngine"),
            patch("pipeline.TextToSpeech"),
            patch("pipeline.EchoCanceller"),
        ):
            mock_pipeline = MagicMock()
            mock_pipeline.state = SessionState.IDLE
            mock_build.return_value = mock_pipeline

            handler = SessionHandler(config)
            handler.set_handle_tts(on_message)
            handler.set_handle_audio(on_audio)

            audio = torch.zeros(768)
            asyncio.get_event_loop().run_until_complete(handler.handle_audio(audio))
            mock_pipeline.process_audio.assert_awaited_once_with(audio)

    def test_handle_audio_logs_when_pipeline_none(self, config, on_message, on_audio):
        from session import SessionHandler

        handler = SessionHandler(config)
        # No callbacks set — pipeline is None
        asyncio.get_event_loop().run_until_complete(
            handler.handle_audio(torch.zeros(768))
        )
        # Should not raise — just log

    def test_state_delegates_to_pipeline(self, config, on_message, on_audio):
        from session import SessionHandler

        with (
            patch("session.build_pipeline") as mock_build,
            patch("pipeline.SileroVADEngine"),
            patch("pipeline.SpeechToText"),
            patch("pipeline.LLMEngine"),
            patch("pipeline.TextToSpeech"),
            patch("pipeline.EchoCanceller"),
        ):
            mock_pipeline = MagicMock()
            mock_pipeline.state = SessionState.THINKING
            mock_build.return_value = mock_pipeline

            handler = SessionHandler(config)
            handler.set_handle_tts(on_message)
            handler.set_handle_audio(on_audio)

            assert handler.state == SessionState.THINKING


class TestLLMError:
    def test_llm_error_sends_error_message(self, config, messages, on_message, on_audio):
        class FailingLLM:
            async def generate_stream(self, messages, system_prompt=None):
                raise RuntimeError("connection refused")
                yield  # make it async generator

            async def close(self):
                pass

        p = _build_pipeline(config, on_message, on_audio, llm=FailingLLM())
        p._vad.configure([_make_vad_result(SpeechState.JUST_ENDED, torch.ones(768))])

        asyncio.get_event_loop().run_until_complete(
            p.process_audio(torch.ones(768))
        )

        errors = [m for m in messages if m["type"] == "error"]
        assert len(errors) == 1
        validated = ErrorMessage.model_validate(errors[0])
        assert validated.code == ErrorCode.LLM_ERROR
        assert validated.retryable is True
        assert "connection refused" in validated.message


class TestTTSError:
    def test_tts_error_sends_error_message(self, config, messages, on_message, on_audio):
        class FailingTTS:
            async def synthesize_stream(self, text, chunk_size=None):
                raise RuntimeError("model not loaded")
                yield  # make it async generator

            async def close(self):
                pass

        llm = FakeLLM(chunks=["hi"])
        p = _build_pipeline(config, on_message, on_audio, llm=llm, tts=FailingTTS())
        p._vad.configure([_make_vad_result(SpeechState.JUST_ENDED, torch.ones(768))])

        asyncio.get_event_loop().run_until_complete(
            p.process_audio(torch.ones(768))
        )

        errors = [m for m in messages if m["type"] == "error"]
        assert len(errors) == 1
        validated = ErrorMessage.model_validate(errors[0])
        assert validated.code == ErrorCode.TTS_ERROR
        assert validated.retryable is True


class TestSessionManagerConflict:
    def test_create_rejects_duplicate_session_id(self):
        from session_manager import SessionConflictError, SessionManager

        config = AppConfig()
        sm = SessionManager(config)
        sm.create("s1")
        with pytest.raises(SessionConflictError):
            sm.create("s1")

    def test_active_sessions_includes_close_callback(self):
        from session_manager import SessionManager

        config = AppConfig()
        sm = SessionManager(config)
        callback = AsyncMock()
        sm.create("s1", close_callback=callback)
        sessions = sm.active_sessions()
        assert len(sessions) == 1
        assert sessions[0][0] == "s1"
        assert sessions[0][2] is callback

    def test_remove_then_create_works(self):
        from session_manager import SessionManager

        config = AppConfig()
        sm = SessionManager(config)
        sm.create("s1")
        sm.remove("s1")
        sm.create("s1")  # should not raise
        assert sm.active_count == 1
