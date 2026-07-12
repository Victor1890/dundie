"""Pipeline orchestrator for VAD -> STT -> LLM -> TTS.

SessionState, ResponseCallback, and AudioCallback are defined here as the
canonical location. session.py imports them from this module.
"""

from __future__ import annotations

import asyncio
import logging
import time
from enum import Enum, auto
from typing import TYPE_CHECKING, Protocol

import torch

from config import AppConfig
from engine.conversation import ConversationManager as _ConversationManager
from engine.conversation import ConversationState
from engine.protocols import LLMEngine, SpeechState, STTEngine, TTSEngine, VADEngine

if TYPE_CHECKING:
    from engine.echo_canceller import EchoCanceller
    from engine.filters import HallucinationFilter
from errors import ErrorCode
from models import (
    ChunkResponse,
    ErrorMessage,
    FullResponse,
    FullTranscription,
    Interrupted,
    PartialTranscription,
)

logger = logging.getLogger(__name__)


class ResponseCallback(Protocol):
    """Protocol for sending messages to client."""

    async def __call__(self, message: dict) -> None: ...


class AudioCallback(Protocol):
    """Protocol for sending audio data to client."""

    async def __call__(self, data: bytes) -> None: ...


class TurnEndCallback(Protocol):
    """Protocol for persisting a completed turn (fire-and-forget)."""

    async def __call__(self, user_text: str, assistant_text: str, latency_ms: float) -> None: ...


class SessionState(Enum):
    """Current session state."""

    IDLE = auto()
    LISTENING = auto()
    THINKING = auto()
    SPEAKING = auto()


class Pipeline:
    """Orchestrates VAD -> STT -> LLM -> TTS for a single session.

    Handles barge-in and echo cancellation. All engine lifecycle is owned
    by this class — SessionHandler delegates to it.
    """

    def __init__(
        self,
        *,
        vad: VADEngine,
        stt: STTEngine,
        llm: LLMEngine,
        tts: TTSEngine,
        echo: EchoCanceller,
        filter: HallucinationFilter,
        conversation: _ConversationManager,
        on_message: ResponseCallback,
        on_audio: AudioCallback,
        on_turn_end: TurnEndCallback | None = None,
        config: AppConfig,
    ) -> None:
        self._config = config

        # Engines (all injected — no construction here)
        self._vad = vad
        self._stt = stt
        self._llm = llm
        self._tts = tts
        self._conversation = conversation
        self._echo = echo
        self._filter = filter

        # Callbacks
        self._on_message = on_message
        self._on_audio = on_audio
        self._on_turn_end = on_turn_end

        # State
        self._state: SessionState = SessionState.IDLE
        self._is_responding: bool = False
        self._is_speaking: bool = False
        self._interrupt_event: asyncio.Event = asyncio.Event()
        self._assistant_stop_time: float = 0.0

        # Partial STT state
        self._last_partial_time: float = 0.0
        self._last_partial_text: str = ""

        # Turn tracking (for on_turn_end callback)
        self._turn_user_text: str = ""

    async def process_audio(self, audio: torch.Tensor) -> None:
        """Process incoming audio chunk.

        Args:
            audio: Float32 tensor at 24kHz, mono.
        """
        # Echo cancellation
        if self._echo.is_echo(audio):
            return

        vad_result = self._vad.process(audio)

        if vad_result.state == SpeechState.JUST_STARTED:
            logger.debug(f"Listening the voice user: {self._state}")

            if self._state in (SessionState.THINKING, SessionState.SPEAKING):
                logger.info("User started speaking during response - interrupting")
                await self.interrupt()
                return

            self._state = SessionState.LISTENING
            self._conversation.user_started_speaking()

        elif vad_result.state == SpeechState.JUST_ENDED:
            if vad_result.audio_chunk is None:
                logger.debug("VAD ended with no audio chunk - skipping")
                return

            # Pre-STT noise gate
            amplitude = vad_result.audio_chunk.abs().max().item()
            if amplitude < 0.01:
                logger.debug(f"Skipping STT - audio too quiet (max amp: {amplitude:.6f})")
                return

            stt_result = await asyncio.to_thread(self._stt.transcribe, vad_result.audio_chunk)

            if not stt_result.text.strip():
                logger.debug("STT returned empty text - skipping response")
                return

            filtered = self._filter.check(stt_result)
            if filtered is None:
                logger.debug("STT output filtered by hallucination filter")
                return

            await self._on_message(
                FullTranscription(text=filtered.text, confidence=filtered.confidence).model_dump()
            )

            self._turn_user_text = filtered.text
            self._conversation.user_stopped_speaking(filtered.text)
            self._last_partial_text = ""
            self._last_partial_time = 0.0

            await self._generate_response()

        elif vad_result.state == SpeechState.SPEAKING:
            if self._config.stt.enable_partial:
                now = time.time() * 1000
                if now - self._last_partial_time >= self._config.stt.partial_interval_ms:
                    self._last_partial_time = now
                    accumulated = self._vad.get_accumulated_audio()
                    if accumulated is not None and len(accumulated) > 2400:
                        partial_result = await asyncio.to_thread(
                            self._stt.transcribe_partial, accumulated
                        )
                        if partial_result.text and partial_result.text != self._last_partial_text:
                            self._last_partial_text = partial_result.text
                            await self._on_message(
                                PartialTranscription(
                                    text=partial_result.text,
                                    confidence=partial_result.confidence,
                                ).model_dump()
                            )

        elif vad_result.state == SpeechState.SILENCE:
            if self._conversation.state == ConversationState.IDLE:
                self._state = SessionState.IDLE

    async def _generate_response(self) -> None:
        """Generate LLM response, then synthesize and stream audio via TTS."""
        logger.debug("[LLM]: Starting")

        self._state = SessionState.THINKING
        self._conversation.assistant_started_speaking()
        self._is_responding = True
        self._interrupt_event.clear()

        context = self._conversation.get_context()
        start_time = time.perf_counter()
        accumulated_text: list[str] = []

        try:
            async for chunk in self._llm.generate_stream(
                context,
                self._config.llm.system_prompt,
            ):
                if self._interrupt_event.is_set():
                    logger.debug("Interrupted during LLM streaming")
                    break

                accumulated_text.append(chunk)
                await self._on_message(ChunkResponse(text=chunk).model_dump())

        except Exception as e:
            logger.error(f"LLM streaming error: {e}")
            await self._on_message(
                ErrorMessage(
                    code=ErrorCode.LLM_ERROR,
                    message=str(e),
                    retryable=True,
                ).model_dump()
            )
            accumulated_text = ["Sorry, something went wrong."]

        full_text = "".join(accumulated_text)
        llm_latency_ms = (time.perf_counter() - start_time) * 1000

        await self._on_message(FullResponse(text=full_text, latency_ms=llm_latency_ms).model_dump())

        if self._interrupt_event.is_set():
            self._conversation.assistant_stopped_speaking(full_text)
            self._is_responding = False
            self._assistant_stop_time = time.time()
            self._state = SessionState.IDLE
            if self._on_turn_end and self._turn_user_text:
                user_text = self._turn_user_text
                self._turn_user_text = ""
                asyncio.create_task(
                    self._on_turn_end(user_text, full_text, llm_latency_ms)
                )
            return

        await self._stream_tts(full_text)

        self._conversation.assistant_stopped_speaking(full_text)
        self._is_responding = False
        self._is_speaking = False
        self._assistant_stop_time = time.time()
        self._state = SessionState.IDLE

        if self._on_turn_end and self._turn_user_text:
            user_text = self._turn_user_text
            self._turn_user_text = ""
            asyncio.create_task(self._on_turn_end(user_text, full_text, llm_latency_ms))

    async def _stream_tts(self, text: str) -> None:
        """Synthesize text to speech and stream audio chunks to client."""
        self._state = SessionState.SPEAKING
        self._is_speaking = True

        tts_start = time.perf_counter()
        first_chunk = True
        chunk_count = 0

        try:
            async for audio_chunk in self._tts.synthesize_stream(text):
                if self._interrupt_event.is_set():
                    logger.debug("Interrupted during TTS streaming")
                    break

                if first_chunk:
                    ttfa_ms = (time.perf_counter() - tts_start) * 1000
                    logger.info(f"[TTS] TTFA: {ttfa_ms:.0f}ms")
                    first_chunk = False

                self._echo.store_tts_audio(audio_chunk)
                await self._on_audio(audio_chunk)
                chunk_count += 1

        except Exception as e:
            logger.error(f"TTS streaming error: {e}")
            await self._on_message(
                ErrorMessage(
                    code=ErrorCode.TTS_ERROR,
                    message=str(e),
                    retryable=True,
                ).model_dump()
            )

        total_ms = (time.perf_counter() - tts_start) * 1000
        logger.debug(f"[TTS] Finished: {chunk_count} chunks in {total_ms:.0f}ms")

    async def interrupt(self) -> None:
        """Interrupt current response (barge-in)."""
        if not self._is_responding and not self._is_speaking:
            return

        self._interrupt_event.set()
        self._is_responding = False
        self._is_speaking = False
        self._conversation.assistant_stopped_speaking("(interrupted)")
        self._assistant_stop_time = time.time()
        self._echo.clear()
        self._last_partial_text = ""
        self._last_partial_time = 0.0
        self._state = SessionState.IDLE
        await self._on_message(Interrupted().model_dump())

    async def shutdown(self) -> None:
        """Release engine resources."""
        await self._llm.close()
        await self._tts.close()
        self._echo.clear()

    @property
    def state(self) -> SessionState:
        return self._state


def build_pipeline(
    config: AppConfig,
    on_message: ResponseCallback,
    on_audio: AudioCallback,
    on_turn_end: TurnEndCallback | None = None,
) -> Pipeline:
    """Create a Pipeline wired to the given callbacks.

    Engine construction lives here (the composition root) — not in Pipeline.__init__.
    All concrete imports are lazy to avoid CUDA / heavy-dep loading at module import.
    """
    from engine.conversation import ConversationManager
    from engine.echo_canceller import EchoCanceller
    from engine.filters import HallucinationFilter
    from engine.llm import LLMEngine
    from engine.silero_vad import VADEngine as SileroVADEngine
    from engine.stt import SpeechToText
    from engine.tts import TextToSpeech

    return Pipeline(
        vad=SileroVADEngine(config.vad),
        stt=SpeechToText(config.stt),
        llm=LLMEngine(config.llm),
        tts=TextToSpeech(config.tts),
        echo=EchoCanceller(config.echo),
        filter=HallucinationFilter(config.filter),
        conversation=ConversationManager(),
        on_message=on_message,
        on_audio=on_audio,
        on_turn_end=on_turn_end,
        config=config,
    )
