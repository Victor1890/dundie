"""Session handler for WebSocket connections."""

from __future__ import annotations

import asyncio
import time
from enum import Enum, auto
from typing import Protocol

import torch
from config import AppConfig, RMSVADConfig, SileroVADConfig
from engine.conversation import ConversationManager, ConversationState
from engine.echo_canceller import EchoCanceller
from engine.llm import LLMEngine
from engine.stt import SpeechToText
from engine.tts import TextToSpeech


class ResponseCallback(Protocol):
    """Protocol for sending messages to client."""

    async def __call__(self, message: dict) -> None: ...


class AudioCallback(Protocol):
    """Protocol for sending audio data to client."""

    async def __call__(self, data: bytes) -> None: ...


class SessionState(Enum):
    """Current session state."""

    IDLE = auto()
    LISTENING = auto()
    THINKING = auto()
    SPEAKING = auto()


class SessionHandler:
    """Per-connection session coordinator.

    Manages VAD -> STT -> LLM -> TTS pipeline for a single WebSocket connection.
    Handles barge-in and echo cancellation.
    """

    def __init__(self, config: AppConfig):
        self._config = config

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
        self._tts = TextToSpeech(self._config.tts)
        self._conversation = ConversationManager()

        # State
        self._state: SessionState = SessionState.IDLE
        self._is_responding: bool = False
        self._is_speaking: bool = False
        self._interrupt_event: asyncio.Event = asyncio.Event()
        self._assistant_stop_time: float = 0.0

        # Echo cancellation
        self._echo = EchoCanceller(self._config.echo)

        # Partial STT state
        self._last_partial_time: float = 0.0
        self._last_partial_text: str = ""

        # Stats
        self._start_time: float = time.time()
        self._total_audio_processed: float = 0.0

    def set_handle_tts(self, handler: ResponseCallback):
        self._handle_tts = handler

    def set_handle_audio(self, handler: AudioCallback):
        self._handle_audio = handler

    async def handle_audio(self, audio: torch.Tensor):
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

        # Echo cancellation: check if mic audio correlates with recent TTS
        if self._echo and self._echo.is_echo(audio):
            return

        # Process VAD
        vad_result = self._vad.process(audio)

        self._total_audio_processed += len(audio) / 24000

        # Handle state transitions
        if vad_result.state == self._speech_state.JUST_STARTED:
            print(f"Listening the voice user: {self._state}")

            if self._state in (SessionState.THINKING, SessionState.SPEAKING):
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
            stt_result = await asyncio.to_thread(
                self._stt.transcribe, vad_result.audio_chunk
            )

            if not stt_result.text.strip():
                print("STT returned empty text - skipping response")
                return

            # Only send non-empty transcriptions
            await self._handle_tts(
                {
                    "type": "full_transcription",
                    "text": stt_result.text,
                    "confidence": stt_result.confidence,
                }
            )

            # Add to conversation
            self._conversation.user_stopped_speaking(stt_result.text)

            # Reset partial STT state
            self._last_partial_text = ""
            self._last_partial_time = 0.0

            # Generate response
            await self._generate_response()

        elif vad_result.state == self._speech_state.SPEAKING:
            # Partial STT: periodically transcribe accumulated audio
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
                            await self._handle_tts({
                                "type": "partial_transcription",
                                "text": partial_result.text,
                                "confidence": partial_result.confidence,
                            })

        elif vad_result.state == self._speech_state.SILENCE:
            if self._conversation.state == ConversationState.IDLE:
                self._state = SessionState.IDLE

    async def _generate_response(self):
        """Generate LLM response, then synthesize and stream audio via TTS."""

        print("[LLM]: Starting")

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

        context = self._conversation.get_context()

        start_time = time.perf_counter()
        accumulated_text = []

        try:
            async for chunk in self._llm.generate_stream(
                context,
                self._config.llm.system_prompt,
            ):
                if self._interrupt_event.is_set():
                    print("Interrupted during LLM streaming")
                    break

                accumulated_text.append(chunk)
                await self._handle_tts({
                    "type": "chunk_response",
                    "text": chunk,
                    "done": False,
                })

        except Exception as e:
            print(f"LLM streaming error: {e}")
            accumulated_text = ["Sorry, something went wrong."]

        full_text = "".join(accumulated_text)
        llm_latency_ms = (time.perf_counter() - start_time) * 1000

        await self._handle_tts({
            "type": "full_response",
            "text": full_text,
            "latency_ms": llm_latency_ms,
            "done": True,
        })

        if self._interrupt_event.is_set():
            self._conversation.assistant_stopped_speaking(full_text)
            self._is_responding = False
            self._assistant_stop_time = time.time()
            self._state = SessionState.IDLE
            return

        await self._stream_tts(full_text)

        self._conversation.assistant_stopped_speaking(full_text)
        self._is_responding = False
        self._is_speaking = False
        self._assistant_stop_time = time.time()
        self._state = SessionState.IDLE

    async def _stream_tts(self, text: str):
        """Synthesize text to speech and stream audio chunks to client."""

        if self._tts is None or self._conversation is None or self._echo is None:
            print("TTS or Conversation or Echo Canceller is not initialized")
            return

        print("Streaming TTS")
        self._state = SessionState.SPEAKING
        self._is_speaking = True

        try:
            async for audio_chunk in self._tts.synthesize_stream(text):
                if self._interrupt_event.is_set():
                    print("Interrupted during TTS streaming")
                    break

                print(f"Streaming TTS chunk: {len(audio_chunk)}")
                self._echo.store_tts_audio(audio_chunk)
                await self._handle_audio(audio_chunk)

        except Exception as e:
            print(f"TTS streaming error: {e}")

        print("[TTS]: Finished")

    async def shutdown(self):
        """Clean up resources."""
        if self._llm:
            await self._llm.close()
        if self._tts:
            await self._tts.close()
        if self._echo:
            self._echo.clear()
            self._echo = None
        self._vad = None
        self._stt = None
        self._llm = None
        self._tts = None
        self._conversation = None

    async def interrupt(self):
        """Interrupt current response (barge-in)."""
        if self._conversation is None:
            return

        if not self._is_responding and not self._is_speaking:
            return
        if self._echo is None:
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
        await self._handle_tts({"type": "interrupted"})

    @property
    def state(self) -> SessionState:
        """Current session state."""
        return self._state

    @property
    def is_responding(self):
        """Check if currently generating a response."""
        return self._is_responding

    def get_stats(self):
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
