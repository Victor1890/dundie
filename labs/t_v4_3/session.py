import asyncio
from typing import Union

import numpy as np
import torch
from fastapi import WebSocket, WebSocketDisconnect

from config import config
from interfaces import IFrameAggregator, IMimiCodec, ISessionManager, ITranscriber, IVADProcessor, ISessionHandler
from models import (
    SessionState,
    TranscriptionPayload,
    InterruptPayload,
    VADState,
)
from utils import calculate_rms, flush_queue

OutputPayload = Union[TranscriptionPayload, InterruptPayload]


class WebSocketSession(ISessionHandler):
    """
    Manages the full lifecycle of one WebSocket session.

    Four concurrent coroutines:
      - inbound_handler  : receives PCM bytes, drives VAD, queues phrases
      - model_loop       : consumes phrases, runs Whisper transcription
      - codec_loop       : consumes 80 ms frames, encodes with Mimi
      - decode_loop      : decodes Mimi codes, publishes to SessionManager

    Decoded audio is published to the shared SessionManager where the
    /ws/audio endpoint picks it up and streams to the client.
    """

    def __init__(
        self,
        ws: WebSocket,
        session_id: str,
        transcriber: ITranscriber,
        vad_processor: IVADProcessor,
        frame_aggregator: IFrameAggregator,
        mimi_codec: IMimiCodec,
        session_manager: ISessionManager,
    ) -> None:
        self._ws = ws
        self._session_id = session_id
        self._transcriber = transcriber
        self._vad_processor = vad_processor
        self._frame_aggregator = frame_aggregator
        self._mimi_codec = mimi_codec
        self._session_manager = session_manager

        self._input_queue: asyncio.Queue[bytes] = asyncio.Queue()
        self._frame_queue: asyncio.Queue[bytes] = asyncio.Queue()
        self._codes_queue: asyncio.Queue[torch.Tensor] = asyncio.Queue()
        self._output_queue: asyncio.Queue[OutputPayload] = asyncio.Queue()
        self._audio_queue: asyncio.Queue[bytes] = self._session_manager.register(session_id)
        self._state = SessionState()
        self._vad_state: VADState = vad_processor.create_state()

    # ------------------------------------------------------------------
    # ISessionHandler
    # ------------------------------------------------------------------

    async def run(self) -> None:
        try:
            await asyncio.gather(
                self._inbound_handler(),
                self._model_loop(),
                self._codec_loop(),
                self._decode_loop(),
                self._outbound_handler(),
                return_exceptions=True,
            )
        finally:
            await self._ws.close()
            print(f"[{self._session_id}] session closed")

    # ------------------------------------------------------------------
    # Private coroutines
    # ------------------------------------------------------------------

    async def _inbound_handler(self) -> None:
        try:
            while self._state.active:
                data = await self._ws.receive_bytes()

                rms = calculate_rms(data)

                # --- Interrupt detection (Phase 2) ---
                if (
                    self._state.is_generating
                    and rms >= config.rms_threshold
                    and self._vad_processor.is_speech(data)
                    and not self._state.interrupt_flag.is_set()
                ):
                    drained = flush_queue(self._input_queue)
                    flush_queue(self._frame_queue)
                    self._vad_state.state = "WAITING"
                    self._vad_state.current_phrase = bytearray()
                    self._vad_state.silence_counter = 0
                    await self._output_queue.put(InterruptPayload())
                    self._state.interrupt_flag.set()
                    self._frame_aggregator.reset()
                    self._mimi_codec.reset_state()
                    print(
                        f"[{self._session_id}] INTERRUPT — "
                        f"flushed {drained} phrases"
                    )
                    continue

                # --- VAD phrase detection ---
                self._vad_state, completed_phrase = self._vad_processor.process_chunk(
                    data, self._vad_state
                )

                if completed_phrase:
                    await self._input_queue.put(completed_phrase)

                # --- Frame aggregation for Mimi encoding ---
                complete_frames = self._frame_aggregator.add_bytes(data)
                for frame in complete_frames:
                    await self._frame_queue.put(frame)

        except WebSocketDisconnect:
            print(f"[{self._session_id}] disconnected")
        except Exception as exc:
            print(f"[{self._session_id}] inbound error: {exc}")
        finally:
            self._state.active = False

    async def _model_loop(self) -> None:
        """
        Consumes completed phrases and runs Whisper transcription.
        """
        try:
            while self._state.active:
                try:
                    phrase = await asyncio.wait_for(
                        self._input_queue.get(),
                        timeout=0.5,
                    )
                except asyncio.TimeoutError:
                    continue

                if self._state.interrupt_flag.is_set():
                    self._state.interrupt_flag.clear()
                    self._input_queue.task_done()
                    print(
                        f"[{self._session_id}] model_loop drop phrase — interrupt")
                    continue

                self._state.is_generating = True

                try:
                    text = await asyncio.to_thread(
                        self._transcriber.transcribe, phrase
                    )

                    if self._state.interrupt_flag.is_set():
                        self._state.interrupt_flag.clear()
                        print(
                            f"[{self._session_id}] model_loop discard result — interrupt"
                        )
                    else:
                        print(f"[{self._session_id}] TRANSCRIPT: {text}")
                        await self._output_queue.put(
                            TranscriptionPayload(text=text)
                        )
                finally:
                    self._state.is_generating = False
                    self._input_queue.task_done()

        except Exception as exc:
            print(f"[{self._session_id}] model error: {exc}")
        finally:
            self._state.active = False

    async def _codec_loop(self) -> None:
        """
        Consumes 80 ms audio frames from the frame aggregator,
        encodes them through Mimi, and queues the resulting codes
        for decoding.
        """
        try:
            while self._state.active:
                try:
                    frame_bytes = await asyncio.wait_for(
                        self._frame_queue.get(),
                        timeout=0.5,
                    )
                except asyncio.TimeoutError:
                    continue

                # Skip encoding if an interrupt is in progress
                if self._state.interrupt_flag.is_set():
                    self._frame_queue.task_done()
                    continue

                try:
                    audio_np = (
                        np.frombuffer(frame_bytes, dtype=np.int16)
                        .astype(np.float32)
                        / 32768.0
                    )
                    # Shape: (batch=1, channels=1, samples=1920)
                    audio_tensor = (
                        torch.from_numpy(audio_np)
                        .unsqueeze(0)
                        .unsqueeze(0)
                        .to(self._mimi_codec._device)
                    )

                    codes = self._mimi_codec.encode(audio_tensor)
                    await self._codes_queue.put(codes)

                except Exception as exc:
                    print(f"[{self._session_id}] codec encode error: {exc}")
                finally:
                    self._frame_queue.task_done()

        except Exception as exc:
            print(f"[{self._session_id}] codec loop error: {exc}")
        finally:
            self._state.active = False

    async def _decode_loop(self) -> None:
        """
        Decodes Mimi codes back to audio waveform and publishes raw PCM
        bytes to the shared SessionManager for streaming to the client.
        """
        try:
            while self._state.active:
                try:
                    codes = await asyncio.wait_for(
                        self._codes_queue.get(),
                        timeout=0.5,
                    )
                except asyncio.TimeoutError:
                    continue

                if self._state.interrupt_flag.is_set():
                    self._codes_queue.task_done()
                    continue

                try:
                    audio_tensor = self._mimi_codec.decode(codes)
                    # audio_tensor shape: (batch=1, channels=1, samples)
                    audio_np = audio_tensor.squeeze().cpu().numpy()
                    # Clip to [-1, 1] and convert to int16
                    audio_np = np.clip(audio_np, -1.0, 1.0)
                    audio_int16 = (audio_np * 32768).astype(np.int16)
                    audio_bytes = audio_int16.tobytes()

                    # Publish to shared manager for audio endpoint
                    await self._audio_queue.put(audio_bytes)

                except Exception as exc:
                    print(f"[{self._session_id}] codec decode error: {exc}")
                finally:
                    self._codes_queue.task_done()

        except Exception as exc:
            print(f"[{self._session_id}] decode loop error: {exc}")
        finally:
            self._state.active = False

    async def _outbound_handler(self) -> None:
        """
        Sends JSON payloads (transcription, interrupt) back to the client.
        Audio streaming is handled separately by the /ws/audio endpoint.
        """
        try:
            while self._state.active:
                try:
                    payload = await asyncio.wait_for(
                        self._output_queue.get(),
                        timeout=0.5,
                    )
                except asyncio.TimeoutError:
                    continue

                await self._ws.send_json(payload.model_dump())
                self._output_queue.task_done()

        except Exception as exc:
            print(f"[{self._session_id}] outbound error: {exc}")
        finally:
            self._state.active = False
