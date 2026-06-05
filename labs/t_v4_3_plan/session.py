"""Session handler for WebSocket connections."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from enum import Enum, auto
from typing import Protocol

from config import AppConfig
from conversation.manager import ConversationManager, ConversationState
from engine.llm import LLMEngine, LLMResponse
from engine.stt import SpeechToText
from engine.vad import SpeechState, VADEngine

try:
    import torch
except ImportError:
    torch = None  # type: ignore[assignment]


class ResponseCallback(Protocol):
    """Protocol for sending messages to client."""

    async def __call__(self, message: dict) -> None: ...


class SessionState(Enum):
    """Current session state."""

    IDLE = auto()
    LISTENING = auto()
    THINKING = auto()
    RESPONDING = auto()


class SessionHandler:
    """Per-connection session coordinator.

    Manages VAD → STT → LLM pipeline for a single WebSocket connection.
    Handles barge-in and echo cancellation.
    """

    def __init__(self, config: AppConfig, send: ResponseCallback) -> None:
        self._config = config
        self._send = send

        # Components (initialized in initialize())
        self._vad: VADEngine | None = None
        self._stt: SpeechToText | None = None
        self._llm: LLMEngine | None = None
        self._conversation: ConversationManager | None = None

        # State
        self._state: SessionState = SessionState.IDLE
        self._is_responding: bool = False
        self._interrupt_event: asyncio.Event = asyncio.Event()
        self._assistant_stop_time: float = 0.0

        # Stats
        self._start_time: float = time.time()
        self._total_audio_processed: float = 0.0

    async def initialize(self) -> None:
        """Initialize all components."""
        self._vad = VADEngine(self._config.vad)
        self._stt = SpeechToText(self._config.stt)
        self._llm = LLMEngine(self._config.llm)
        self._conversation = ConversationManager()

        # Initialize LLM (async)
        await self._llm.initialize()

        # Initialize VAD (loads model)
        self._vad.initialize()

        self._state = SessionState.IDLE

    async def handle_audio(self, audio: torch.Tensor) -> None:
        """Process incoming audio chunk.

        Args:
            audio: Float32 tensor at 24kHz, mono.
        """
        if self._vad is None or self._stt is None or self._llm is None:
            raise RuntimeError("Session not initialized")

        # Echo cancellation: skip if assistant just stopped
        if self._assistant_stop_time > 0:
            elapsed = (time.time() - self._assistant_stop_time) * 1000
            if elapsed < self._config.vad.echo_cooldown_ms:
                return
            self._assistant_stop_time = 0.0

        # Process VAD
        vad_result = self._vad.process(audio)
        self._total_audio_processed += len(audio) / 24000

        # Handle state transitions
        if vad_result.state == SpeechState.JUST_STARTED:
            self._state = SessionState.LISTENING
            if self._conversation:
                self._conversation.user_started_speaking()

        elif vad_result.state == SpeechState.JUST_ENDED:
            # Transcribe and generate response
            if vad_result.audio_chunk is not None and self._conversation:
                # Run STT in thread pool to avoid blocking
                stt_result = await asyncio.to_thread(
                    self._stt.transcribe, vad_result.audio_chunk
                )

                # Send transcription
                await self._send({
                    "type": "transcription",
                    "text": stt_result.text,
                    "confidence": stt_result.confidence,
                })

                # Add to conversation
                self._conversation.user_stopped_speaking(stt_result.text)

                # Generate response if we have valid text
                if stt_result.text.strip():
                    await self._generate_response()

        elif vad_result.state == SpeechState.SILENCE:
            if self._conversation and self._conversation.state == ConversationState.IDLE:
                self._state = SessionState.IDLE

    async def _generate_response(self) -> None:
        """Generate LLM response and send it."""
        if self._llm is None or self._conversation is None:
            return

        self._state = SessionState.THINKING
        self._conversation.assistant_started_speaking()
        self._is_responding = True
        self._interrupt_event.clear()

        # Get context
        context = self._conversation.get_context()

        # Generate response
        response = await self._llm.generate(context)

        # Check for interrupt
        if self._interrupt_event.is_set():
            return

        # Send response
        await self._send({
            "type": "response",
            "text": response.text,
            "latency_ms": response.latency_ms,
        })

        # Update state
        self._conversation.assistant_stopped_speaking(response.text)
        self._is_responding = False
        self._assistant_stop_time = time.time()
        self._state = SessionState.IDLE

    async def shutdown(self) -> None:
        """Clean up resources."""
        if self._llm:
            await self._llm.close()
        self._vad = None
        self._stt = None
        self._llm = None
        self._conversation = None

    def interrupt(self) -> None:
        """Interrupt current response (barge-in)."""
        if self._is_responding:
            self._interrupt_event.set()
            self._is_responding = False
            if self._conversation:
                self._conversation.assistant_stopped_speaking("(interrupted)")
            self._assistant_stop_time = time.time()
            self._state = SessionState.IDLE

    @property
    def state(self) -> SessionState:
        """Current session state."""
        return self._state

    @property
    def is_responding(self) -> bool:
        """Check if currently generating a response."""
        return self._is_responding

    def get_stats(self) -> dict:
        """Get session statistics."""
        return {
            "state": self._state.name,
            "uptime_s": time.time() - self._start_time,
            "audio_processed_s": self._total_audio_processed,
            "vad_stats": self._vad.stats if self._vad else {},
            "stt_stats": self._stt.stats if self._stt else {},
            "llm_stats": self._llm.stats if self._llm else {},
            "conversation_turns": self._conversation.turn_count if self._conversation else 0,
        }
