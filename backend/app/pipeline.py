"""Pipeline orchestrator for VAD -> STT -> LLM -> TTS.

SessionState, ResponseCallback, and AudioCallback are defined here as the
canonical location. session.py imports them from this module.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable
from enum import Enum, auto
from typing import TYPE_CHECKING, Protocol

import torch
from config import AppConfig
from core.conversation import ConversationManager as _ConversationManager
from core.conversation import ConversationState
from core.protocols import LLMEngine, SpeechState, STTEngine, TTSEngine, VADEngine

if TYPE_CHECKING:
    from core.echo_canceller import EchoCanceller
    from core.filters import HallucinationFilter
from models import (
    ChunkResponse,
    ErrorCode,
    ErrorMessage,
    FullResponse,
    FullTranscription,
    Interrupted,
    PartialTranscription,
)

logger = logging.getLogger(__name__)

SaveMessageFn = Callable[..., Awaitable[None]]


class ResponseCallback(Protocol):
    """Protocol for sending messages to client."""

    async def __call__(self, message: dict) -> None: ...


class AudioCallback(Protocol):
    """Protocol for sending audio data to client."""

    async def __call__(self, data: bytes) -> None: ...


class TurnEndCallback(Protocol):
    """Protocol for persisting a completed turn (fire-and-forget)."""

    async def __call__(self, user_text: str,
                       assistant_text: str, latency_ms: float) -> None: ...


class SessionState(Enum):
    """Current session state."""

    IDLE = auto()
    LISTENING = auto()
    THINKING = auto()
    SPEAKING = auto()


class Pipeline:
    """Orchestrates VAD -> STT -> LLM -> TTS for a single session.

    Handles barge-in and echo cancellation. Callbacks are set lazily
    via set_handle_tts() and set_handle_audio() — engines build once
    both are registered.
    """

    def __init__(
        self,
        *,
        config: AppConfig,
        session_db_id: int | None = None,
        save_message: SaveMessageFn | None = None,
    ) -> None:
        self._config = config
        self._session_db_id = session_db_id
        self._save_message = save_message

        # Engines (built lazily when callbacks are set)
        self._vad: VADEngine | None = None
        self._stt: STTEngine | None = None
        self._llm: LLMEngine | None = None
        self._tts: TTSEngine | None = None
        self._conversation: _ConversationManager | None = None
        self._echo: EchoCanceller | None = None
        self._filter: HallucinationFilter | None = None

        # Callbacks (set lazily)
        self._on_message: ResponseCallback | None = None
        self._on_audio: AudioCallback | None = None
        self._on_turn_end: TurnEndCallback | None = None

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

        # Latency tracking — set per process_audio call
        self._process_start_time: float = 0.0
        self._last_chunk_time: float = 0.0

    def set_handle_tts(self, handler: ResponseCallback) -> None:
        """Register message callback. Triggers engine build if audio callback also set."""
        self._on_message = handler
        self._try_build_engines()

    def set_handle_audio(self, handler: AudioCallback) -> None:
        """Register audio callback. Triggers engine build if message callback also set."""
        self._on_audio = handler
        self._try_build_engines()

    def _elapsed_ms(self, since: float) -> float:
        """Milliseconds elapsed since `since`."""
        return (time.perf_counter() - since) * 1000

    def _try_build_engines(self) -> None:
        """Build engines once both callbacks are registered."""
        if self._vad is not None:
            return
        if self._on_message is None or self._on_audio is None:
            return

        from core.conversation import ConversationManager
        from core.echo_canceller import EchoCanceller
        from core.filters import HallucinationFilter
        from core.llm import LLMEngine
        from core.silero_vad import VADEngine as SileroVADEngine
        from core.stt import SpeechToText
        from core.tts import TextToSpeech

        self._vad = SileroVADEngine(self._config.vad)
        self._stt = SpeechToText(self._config.stt)
        self._llm = LLMEngine(self._config.llm)
        self._tts = TextToSpeech(self._config.tts)
        self._echo = EchoCanceller(self._config.echo)
        self._filter = HallucinationFilter(self._config.filter)
        self._conversation = ConversationManager()

        # Wire up turn-end callback if we have persistence
        if self._session_db_id is not None and self._save_message is not None:
            session_db_id = self._session_db_id
            save_message = self._save_message

            async def _on_turn_end(user_text: str, assistant_text: str, latency_ms: float) -> None:
                await save_message(session_db_id, "user", user_text)
                await save_message(
                    session_db_id, "assistant", assistant_text, latency_ms=latency_ms
                )

            self._on_turn_end = _on_turn_end

        logger.debug("Pipeline engines built")

    async def process_audio(self, audio: torch.Tensor) -> None:
        """Process incoming audio chunk.

        Args:
            audio: Float32 tensor at 24kHz, mono.
        """
        if self._vad is None or self._echo is None:
            logger.error(
                "process_audio called but engines not built — callbacks not both registered"
            )
            return

        # Echo cancellation
        if self._echo.is_echo(audio):
            return

        self._process_start_time = time.perf_counter()
        vad_result = self._vad.process(audio)

        if vad_result.state == SpeechState.JUST_STARTED:
            logger.debug(f"Listening the voice user: {self._state}")

            if self._state in (SessionState.THINKING, SessionState.SPEAKING):
                logger.info(
                    "User started speaking during response - interrupting")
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
                logger.debug(
                    f"Skipping STT - audio too quiet (max amp: {amplitude:.6f})")
                return

            stt_result = await asyncio.to_thread(self._stt.transcribe, vad_result.audio_chunk)

            if not stt_result.text.strip():
                logger.debug("STT returned empty text - skipping response")
                return

            filtered = self._filter.check(stt_result)
            if filtered is None:
                logger.debug("STT output filtered by hallucination filter")
                return

            stt_latency_ms = self._elapsed_ms(self._process_start_time)
            await self._on_message(
                FullTranscription(
                    text=filtered.text,
                    confidence=filtered.confidence,
                    latency_ms=stt_latency_ms,
                ).model_dump()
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
                            stt_latency_ms = self._elapsed_ms(self._process_start_time)
                            await self._on_message(
                                PartialTranscription(
                                    text=partial_result.text,
                                    confidence=partial_result.confidence,
                                    latency_ms=stt_latency_ms,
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
        self._last_chunk_time = time.perf_counter()
        accumulated_text: list[str] = []

        try:
            async for chunk in self._llm.generate_stream(
                context,
                self._config.llm.system_prompt,
            ):
                if self._interrupt_event.is_set():
                    logger.debug("Interrupted during LLM streaming")
                    break

                now = time.perf_counter()
                chunk_latency_ms = (now - self._last_chunk_time) * 1000
                self._last_chunk_time = now

                accumulated_text.append(chunk)
                chunk_msg = ChunkResponse(text=chunk, latency_ms=chunk_latency_ms)
                await self._on_message(chunk_msg.model_dump())

        except Exception as e:
            logger.error(f"LLM streaming error: {e}")
            elapsed_ms = self._elapsed_ms(self._process_start_time)
            await self._on_message(
                ErrorMessage(
                    code=ErrorCode.LLM_ERROR,
                    message=str(e),
                    retryable=True,
                    latency_ms=elapsed_ms,
                ).model_dump()
            )
            accumulated_text = ["Sorry, something went wrong."]

        full_text = "".join(accumulated_text)
        llm_latency_ms = self._elapsed_ms(self._last_chunk_time)

        await self._on_message(FullResponse(text=full_text, latency_ms=llm_latency_ms).model_dump())

        if self._interrupt_event.is_set():
            self._conversation.assistant_stopped_speaking(full_text)
            self._is_responding = False
            self._assistant_stop_time = time.time()
            self._state = SessionState.IDLE
            if self._on_turn_end and self._turn_user_text:
                user_text = self._turn_user_text
                self._turn_user_text = ""
                asyncio.create_task(self._on_turn_end(
                    user_text, full_text, llm_latency_ms))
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
            asyncio.create_task(self._on_turn_end(
                user_text, full_text, llm_latency_ms))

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
                    ttfa_ms = self._elapsed_ms(tts_start)
                    logger.info(f"[TTS] TTFA: {ttfa_ms:.0f}ms")
                    first_chunk = False

                self._echo.store_tts_audio(audio_chunk)
                await self._on_audio(audio_chunk)
                chunk_count += 1

        except Exception as e:
            logger.error(f"TTS streaming error: {e}")
            elapsed_ms = self._elapsed_ms(self._process_start_time)
            await self._on_message(
                ErrorMessage(
                    code=ErrorCode.TTS_ERROR,
                    message=str(e),
                    retryable=True,
                    latency_ms=elapsed_ms,
                ).model_dump()
            )

        total_ms = self._elapsed_ms(tts_start)
        logger.debug(
            f"[TTS] Finished: {chunk_count} chunks in {total_ms:.0f}ms")

    async def interrupt(self) -> None:
        """Interrupt current response (barge-in)."""
        if not self._is_responding and not self._is_speaking:
            return

        self._interrupt_event.set()
        self._is_responding = False
        self._is_speaking = False
        if self._conversation is not None:
            self._conversation.assistant_stopped_speaking("(interrupted)")
        self._assistant_stop_time = time.time()
        if self._echo is not None:
            self._echo.clear()
        self._last_partial_text = ""
        self._last_partial_time = 0.0
        self._state = SessionState.IDLE
        if self._on_message is not None:
            if self._process_start_time:
                elapsed_ms = self._elapsed_ms(self._process_start_time)
            else:
                elapsed_ms = 0.0
            await self._on_message(Interrupted(latency_ms=elapsed_ms).model_dump())

    async def shutdown(self) -> None:
        """Release engine resources."""
        if self._llm is not None:
            await self._llm.close()
        if self._tts is not None:
            await self._tts.close()
        if self._echo is not None:
            self._echo.clear()

    @property
    def state(self) -> SessionState:
        return self._state

    @property
    def session_db_id(self) -> int | None:
        """DB session ID — set at creation, used to close DB row."""
        return self._session_db_id
