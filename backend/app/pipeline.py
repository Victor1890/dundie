"""Pipeline orchestrator for VAD -> STT -> LLM -> TTS.

SessionState, ResponseCallback, AudioCallback, and TurnEndCallback are
defined here as the canonical location. Other modules import them from
this module.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable
from enum import Enum, auto
from typing import Protocol

import torch
from config import AppConfig, get_device
from core.conversation import ConversationManager, ConversationState
from core.echo_canceller import EchoCanceller
from core.filters import HallucinationFilter
from core.grammar import GrammarAnalyzer
from core.protocols import LLMEngine, SpeechState, STTEngine, TTSEngine, VADEngine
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


def _elapsed_ms(since: float) -> float:
    """Milliseconds elapsed since `since`."""
    return (time.perf_counter() - since) * 1000


class Pipeline:
    """Orchestrates VAD -> STT -> LLM -> TTS for a single session.

    All engines and callbacks are injected at construction.
    Handles barge-in and echo cancellation.
    """

    def __init__(
        self,
        *,
        config: AppConfig,
        vad: VADEngine,
        stt: STTEngine,
        llm: LLMEngine,
        tts: TTSEngine,
        echo: EchoCanceller,
        filter: HallucinationFilter,
        conversation: ConversationManager,
        on_message: ResponseCallback,
        on_audio: AudioCallback,
        on_turn_end: TurnEndCallback | None = None,
        grammar: GrammarAnalyzer | None = None,
    ) -> None:
        self._config = config

        # Engines
        self._vad = vad
        self._stt = stt
        self._llm = llm
        self._tts = tts
        self._echo = echo
        self._filter = filter
        self._conversation = conversation
        self._grammar = grammar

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

        # Latency tracking — set per process_audio call
        self._process_start_time: float = 0.0
        self._last_chunk_time: float = 0.0

    async def process_audio(self, audio: torch.Tensor) -> None:
        """Process incoming audio chunk.

        Args:
            audio: Float32 tensor at 24kHz, mono.
        """
        # Echo cancellation
        if self._echo.is_echo(audio):
            return

        self._process_start_time = time.perf_counter()
        vad_result = self._vad.process(audio)

        if vad_result.state != SpeechState.SILENCE:
            logger.info(
                f"VAD state: {vad_result.state}, confidence: {vad_result.confidence:.3f}")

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

            stt_latency_ms = _elapsed_ms(self._process_start_time)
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

            if self._grammar and self._config.grammar.enabled:
                asyncio.create_task(self._run_grammar(filtered.text))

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
                            stt_latency_ms = _elapsed_ms(
                                self._process_start_time)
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
        print("[LLM]: Starting")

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
                    print("[LLM]: Interrupted during LLM streaming")
                    break

                now = time.perf_counter()
                chunk_latency_ms = (now - self._last_chunk_time) * 1000
                self._last_chunk_time = now

                accumulated_text.append(chunk)
                chunk_msg = ChunkResponse(
                    text=chunk, latency_ms=chunk_latency_ms)
                await self._on_message(chunk_msg.model_dump())

        except Exception as e:
            print(f"[LLM]: LLM streaming error: {e}")
            elapsed_ms = _elapsed_ms(self._process_start_time)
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
        llm_latency_ms = _elapsed_ms(self._last_chunk_time)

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
                    ttfa_ms = _elapsed_ms(tts_start)
                    logger.info(f"[TTS] TTFA: {ttfa_ms:.0f}ms")
                    first_chunk = False

                self._echo.store_tts_audio(audio_chunk)
                await self._on_audio(audio_chunk)
                chunk_count += 1

        except Exception as e:
            logger.error(f"TTS streaming error: {e}")
            elapsed_ms = _elapsed_ms(self._process_start_time)
            await self._on_message(
                ErrorMessage(
                    code=ErrorCode.TTS_ERROR,
                    message=str(e),
                    retryable=True,
                    latency_ms=elapsed_ms,
                ).model_dump()
            )

        total_ms = _elapsed_ms(tts_start)
        logger.debug(
            f"[TTS] Finished: {chunk_count} chunks in {total_ms:.0f}ms")

    async def _run_grammar(self, text: str) -> None:
        """Run grammar analysis and send insight to client."""
        if self._grammar is None:
            return
        insight = await self._grammar.analyze(text)
        await self._on_message(insight.model_dump())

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
                elapsed_ms = _elapsed_ms(self._process_start_time)
            else:
                elapsed_ms = 0.0
            await self._on_message(Interrupted(latency_ms=elapsed_ms).model_dump())

    async def shutdown(self) -> None:
        """Release engine resources."""
        if self._llm is not None:
            await self._llm.close()
        if self._tts is not None:
            await self._tts.close()
        if self._grammar is not None:
            await self._grammar.close()
        if self._echo is not None:
            self._echo.clear()

    @property
    def state(self) -> SessionState:
        return self._state


def build_pipeline(
    config: AppConfig,
    on_message: ResponseCallback,
    on_audio: AudioCallback,
    session_db_id: int | None = None,
    save_message: SaveMessageFn | None = None,
) -> Pipeline:
    """Build a fully-wired Pipeline.

    Constructs all engines from config, wires persistence callback, and
    returns a ready Pipeline. Call on WS connect (lazy CUDA load).
    """
    from core.llm import LLMEngine
    from core.silero_vad import VADEngine as SileroVADEngine
    from core.stt import SpeechToText

    logger.info("Building pipeline engines...")
    vad = SileroVADEngine(config.vad)
    logger.info("VAD ready")
    stt = SpeechToText(config.stt)
    logger.info("STT ready")
    llm = LLMEngine(config.llm)
    logger.info("LLM ready")

    device = get_device()
    if config.tts.backend == "mlx" or (config.tts.backend == "auto" and device == "mps"):
        from core.tts_mlx import MLXTextToSpeech
        tts = MLXTextToSpeech(config.tts)
    else:
        from core.tts import TextToSpeech
        tts = TextToSpeech(config.tts)
    logger.info("TTS ready")

    import subprocess
    r = subprocess.run(["ps", "-o", "rss=", "-p", str(subprocess.run(["pgrep", "-f", "python"],
                       capture_output=True, text=True).stdout.strip())], capture_output=True, text=True)
    if r.stdout.strip():
        rss_mb = int(r.stdout.strip()) / 1024
        logger.info(f"Process RSS: {rss_mb:.0f} MB")

    echo = EchoCanceller(config.echo)
    filt = HallucinationFilter(config.filter)
    conversation = ConversationManager()

    grammar: GrammarAnalyzer | None = None
    if config.grammar.enabled:
        from core.grammar import GrammarAnalyzer as _GrammarAnalyzer
        grammar = _GrammarAnalyzer(config.grammar, config.llm)
        logger.info("Grammar analyzer ready")

    on_turn_end: TurnEndCallback | None = None
    if session_db_id is not None and save_message is not None:
        async def _on_turn_end(user_text: str, assistant_text: str, latency_ms: float) -> None:
            await save_message(session_db_id, "user", user_text)
            await save_message(
                session_db_id, "assistant", assistant_text, latency_ms=latency_ms
            )
        on_turn_end = _on_turn_end

    return Pipeline(
        config=config,
        vad=vad,
        stt=stt,
        llm=llm,
        tts=tts,
        echo=echo,
        filter=filt,
        conversation=conversation,
        on_message=on_message,
        on_audio=on_audio,
        on_turn_end=on_turn_end,
        grammar=grammar,
    )
