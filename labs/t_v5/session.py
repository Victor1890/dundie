"""Session handler for WebSocket connections."""

from __future__ import annotations

import asyncio
import time
from enum import Enum, auto
from typing import Protocol

import torch
from config import AppConfig, RMSVADConfig, SileroVADConfig
from engine.conversation import ConversationManager, ConversationState
from engine.llm import LLMEngine
from engine.stt import SpeechToText


class ResponseCallback(Protocol):
    """Protocol for sending messages to client."""

    async def __call__(self, message: dict) -> None: ...


class SessionState(Enum):
    """Current session state."""

    IDLE = auto()
    LISTENING = auto()
    THINKING = auto()


class SessionHandler:
    """Per-connection session coordinator.

    Manages VAD → STT → LLM pipeline for a single WebSocket connection.
    Handles barge-in and echo cancellation.
    """

    def __init__(self, config: AppConfig, send: ResponseCallback) -> None:
        self._config = config
        self._send = send

        if self._config.vad_type == "silero":
            from engine.sileto_vad import SpeechState as SileroSpeechState
            from engine.sileto_vad import VADEngine as SileroVADEngine

            self._vad_config = SileroVADConfig()
            self._vad = SileroVADEngine(self._vad_config)
            self._speech_state = SileroSpeechState
        else:
            from engine.vad import SpeechState as RMSSpeechState
            from engine.vad import VADEngine

            self._vad_config = RMSVADConfig()
            self._vad = VADEngine(self._vad_config)
            self._speech_state = RMSSpeechState

        self._stt = SpeechToText(self._config.stt)
        self._llm = LLMEngine(self._config.llm)
        self._conversation = ConversationManager()

        # State
        self._state: SessionState = SessionState.IDLE
        self._is_responding: bool = False
        self._interrupt_event: asyncio.Event = asyncio.Event()
        self._assistant_stop_time: float = 0.0

        # Stats
        self._start_time: float = time.time()
        self._total_audio_processed: float = 0.0

    async def handle_audio(self, audio: torch.Tensor) -> None:
        """Process incoming audio chunk.

        Args:
            audio: Float32 tensor at 24kHz, mono.
        """
        if self._stt is None:
            print("STT is not initialized")
            return

        if self._vad is None:
            print("VAD is not initialized")
            return

        if self._conversation is None:
            print("Conversation is not initialized")
            return

        # Echo cancellation: skip if assistant just stopped
        if self._assistant_stop_time > 0:
            print("Canceling the Echo")
            elapsed = (time.time() - self._assistant_stop_time) * 1000
            if elapsed < self._vad_config.echo_cooldown_ms:
                return
            self._assistant_stop_time = 0.0

        # Process VAD
        vad_result = self._vad.process(audio)
        # if vad_result.state in [self._speech_state.JUST_STARTED, self._speech_state.JUST_ENDED]:
        #     print(
        #         f"vad_type: {self._config.vad_type} and vad_result: {vad_result}")

        self._total_audio_processed += len(audio) / 24000

        # Handle state transitions
        if vad_result.state == self._speech_state.JUST_STARTED:
            print(f"Listening the voice user: {self._state}")

            if self._state == SessionState.THINKING:
                print("User started speaking during response - interrupting")
                await self.interrupt()
                return

            self._state = SessionState.LISTENING
            self._conversation.user_started_speaking()

        elif vad_result.state == self._speech_state.JUST_ENDED:
            if vad_result.audio_chunk is None:
                print("STT returned empty text - skipping response")
                return

            # Pre-STT noise gate: skip if audio is too quiet
            amplitude = vad_result.audio_chunk.abs().max().item()
            if amplitude < 0.01:
                print(
                    f"Skipping STT - audio too quiet (max amp: {amplitude:.6f})")
                return

            # Run STT in thread pool to avoid blocking
            stt_result = await asyncio.to_thread(self._stt.transcribe, vad_result.audio_chunk)

            if not stt_result.text.strip():
                print("STT returned empty text - skipping response")
                return

            # Only send non-empty transcriptions
            await self._send({
                "type": "transcription",
                "text": stt_result.text,
                "confidence": stt_result.confidence,
            })

            # Add to conversation
            self._conversation.user_stopped_speaking(stt_result.text)

            # Generate response
            await self._generate_response()

        elif vad_result.state == self._speech_state.SILENCE:
            if self._conversation.state == ConversationState.IDLE:
                self._state = SessionState.IDLE

    async def _generate_response(self) -> None:
        """Generate LLM response with streaming and send chunks."""

        if self._llm is None:
            print("LLM is not initialized")
            return

        if self._conversation is None:
            print("Conversation is not initialized")
            return

        self._state = SessionState.THINKING
        self._conversation.assistant_started_speaking()
        self._is_responding = True
        self._interrupt_event.clear()

        # Get context
        context = self._conversation.get_context()

        # Generate response with streaming
        start_time = time.perf_counter()
        accumulated_text = []

        try:
            async for chunk in self._llm.generate_stream(
                context,
                self._config.llm.system_prompt
            ):
                # Check for interrupt before sending each chunk
                if self._interrupt_event.is_set():
                    print("Interrupted during streaming")
                    break

                accumulated_text.append(chunk)
                await self._send(
                    {
                        "type": "response_chunk",
                        "text": chunk,
                        "done": False,
                    }
                )

        except Exception as e:
            print(f"LLM streaming error: {e}")
            accumulated_text = ["Sorry, something went wrong."]

        # Send completion marker
        full_text = "".join(accumulated_text)
        latency_ms = (time.perf_counter() - start_time) * 1000

        await self._send(
            {
                "type": "response",
                "text": full_text,
                "latency_ms": latency_ms,
                "done": True,
            }
        )

        # Update state
        self._conversation.assistant_stopped_speaking(full_text)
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

    async def interrupt(self) -> None:
        """Interrupt current response (barge-in)."""
        if not self._is_responding or self._conversation is None:
            return

        self._interrupt_event.set()
        self._is_responding = False
        self._conversation.assistant_stopped_speaking("(interrupted)")
        self._assistant_stop_time = time.time()
        self._state = SessionState.IDLE
        await self._send({"type": "interrupted"})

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
            "conversation_turns": self._conversation.turn_count
            if self._conversation
            else 0,
        }
