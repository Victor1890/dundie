import asyncio
from typing import Union

from fastapi import WebSocket, WebSocketDisconnect

from interfaces import ITranscriber, IVADProcessor, ISessionHandler
from models import (
    VADState,
    TranscriptionPayload,
    InterruptPayload,
    SessionState,
)

OutputPayload = Union[TranscriptionPayload, InterruptPayload]


def flush_queue(q: asyncio.Queue) -> int:
    """Drain all pending items from a queue. Returns count removed."""
    count = 0
    while True:
        try:
            q.get_nowait()
            q.task_done()
            count += 1
        except asyncio.QueueEmpty:
            break
    return count


class WebSocketSession(ISessionHandler):
    """
    Manages the full lifecycle of one WebSocket session.

    Three concurrent coroutines:
      - inbound_handler  : receives PCM bytes, drives VAD, queues phrases
      - model_loop       : consumes phrases, runs transcription, queues results
      - outbound_handler : sends JSON payloads back to the client
    """

    def __init__(
        self,
        ws: WebSocket,
        session_id: str,
        transcriber: ITranscriber,
        vad_processor: IVADProcessor,
    ) -> None:
        self._ws = ws
        self._session_id = session_id
        self._transcriber = transcriber
        self._vad_processor = vad_processor

        self._input_queue: asyncio.Queue[bytes] = asyncio.Queue()
        self._output_queue: asyncio.Queue[OutputPayload] = asyncio.Queue()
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

                speech_detected = self._vad_processor.is_speech(data)

                # TODO: Check what's going on with this interrupt logic.
                # It's currently disabled because the VAD is behaving erratically and causing too many false positives,
                # which in turn causes the model loop to be flooded with interrupts

                # if (
                #     self._state.is_generating
                #     and speech_detected
                #     and not self._state.interrupt_flag.is_set()
                # ):
                #     drained = flush_queue(self._input_queue)
                #     self._vad_state.state = "WAITING"
                #     self._vad_state.current_phrase = bytearray()
                #     self._vad_state.silence_counter = 0
                #     await self._output_queue.put(InterruptPayload())
                #     self._state.interrupt_flag.set()
                #     print(
                #         f"[{self._session_id}] INTERRUPT — "
                #         f"flushed {drained} phrases"
                #     )

                self._vad_state, completed_phrase = self._vad_processor.process_chunk(
                    data, self._vad_state
                )

                if completed_phrase:
                    await self._input_queue.put(completed_phrase)

        except WebSocketDisconnect:
            print(f"[{self._session_id}] disconnected")
        except Exception as exc:
            print(f"[{self._session_id}] inbound error: {exc}")
        finally:
            self._state.active = False

    async def _model_loop(self) -> None:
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

    async def _outbound_handler(self) -> None:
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
