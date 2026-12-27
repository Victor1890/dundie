"""WS /ws/transcriptions: one call at a time."""

from __future__ import annotations

import asyncio
import logging
import time
import uuid
from pathlib import Path

from config import get_config
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from call.limits import CallLimits
from call.messages import (
    AssistantText,
    CallEnded,
    CallWarning,
    CallWarningCleared,
    ErrorMessage,
    FullResponse,
    FullTranscription,
    Overloaded,
    SessionReady,
    Speaking,
)
from call.relay import DuplexError, DuplexRelay, RelayCallbacks, UtteranceTracker
from call.transcript import LearnerTranscript
from call.transcript import transcribe_cpu as _transcribe

logger = logging.getLogger(__name__)

router = APIRouter()


_call_active = False  # one call at a time, like the model server


def call_active() -> bool:
    """True while this process relays a call."""
    return _call_active


async def _browser_left(websocket: WebSocket) -> None:
    """Returns when the browser disconnects. Drops audio that comes before the call is live."""
    while (await websocket.receive())["type"] != "websocket.disconnect":
        pass


@router.websocket("/ws/transcriptions")
async def ws_endpoint_transcription(websocket: WebSocket):
    """Relay browser audio to the model server and Eimy's audio back."""
    global _call_active
    await websocket.accept()

    session_id = websocket.query_params.get("session_id") or str(uuid.uuid4())

    t0 = time.perf_counter()

    def ms() -> float:
        return (time.perf_counter() - t0) * 1000

    async def send_error(message: str, retryable: bool) -> None:
        await websocket.send_json(
            ErrorMessage(message=message, retryable=retryable, latency_ms=ms()).model_dump()
        )

    if _call_active:
        await send_error("busy", True)
        await websocket.close()
        return
    _call_active = True

    cfg = get_config().duplex
    relay: DuplexRelay | None = None
    tracker: UtteranceTracker | None = None
    transcript: LearnerTranscript | None = None
    limits: CallLimits | None = None
    try:

        async def on_speaking(speaking: bool) -> None:
            await websocket.send_json(Speaking(speaking=speaking).model_dump())

        async def on_utterance(text: str) -> None:
            try:
                await websocket.send_json(FullResponse(text=text, latency_ms=ms()).model_dump())
            except Exception:  # call already over
                pass

        tracker = UtteranceTracker(on_speaking, on_utterance)

        async def on_learner_text(text: str, confidence: float) -> None:
            try:
                await websocket.send_json(
                    FullTranscription(
                        text=text, confidence=confidence, latency_ms=ms()
                    ).model_dump()
                )
            except Exception:  # call already over
                pass

        async def on_warning(reason: str, seconds_left: int) -> None:
            await websocket.send_json(
                CallWarning(reason=reason, seconds_left=seconds_left).model_dump()  # type: ignore[arg-type]
            )

        async def on_cleared() -> None:
            await websocket.send_json(CallWarningCleared().model_dump())

        async def on_limit(reason: str) -> None:
            logger.info(f"[{session_id}] Call ended: {reason}")
            await websocket.send_json(CallEnded(reason=reason).model_dump())  # type: ignore[arg-type]
            await websocket.close()

        lim = get_config().call_limits
        limits = CallLimits(
            lim.time_limit_s, lim.silence_limit_s, lim.warn_s, on_warning, on_cleared, on_limit
        )
        transcript = LearnerTranscript(on_learner_text, _transcribe, on_speech=limits.speech)

        async def on_audio(frame: bytes) -> None:
            await websocket.send_bytes(frame)
            await tracker.audio(frame)

        async def on_text(text: str) -> None:
            tracker.text(text)
            await websocket.send_json(AssistantText(text=text).model_dump())

        async def on_overloaded() -> None:
            await websocket.send_json(Overloaded(latency_ms=ms()).model_dump())

        async def on_end(reason: str) -> None:
            await send_error(reason, False)
            await websocket.close()

        relay = DuplexRelay(
            cfg,
            Path(cfg.prompt_file).read_text(encoding="utf-8").strip(),
            RelayCallbacks(on_audio, on_text, on_end),
        )

        async def start() -> None:
            await relay.start()
            # session_ready only once the model is ready (about 5 to 6 s)
            await websocket.send_json(
                SessionReady(session_id=session_id, latency_ms=ms()).model_dump()
            )

        starting = asyncio.create_task(start())
        left = asyncio.create_task(_browser_left(websocket))
        try:
            await asyncio.wait({starting, left}, return_when=asyncio.FIRST_COMPLETED)
            if left.done():
                raise WebSocketDisconnect
            await starting
        except DuplexError as e:
            logger.error(f"[{session_id}] Model server: {e}")
            await send_error("busy" if e.busy else str(e), e.busy)
            return
        finally:
            starting.cancel()
            left.cancel()
            await asyncio.gather(starting, left, return_exceptions=True)
        limits.start()
        logger.info(f"[{session_id}] Call started")

        while True:
            data = await websocket.receive_bytes()
            transcript.feed(data)
            if not relay.feed(data):
                await on_overloaded()
    except WebSocketDisconnect:
        logger.info(f"[{session_id}] Client disconnected")
    except Exception as e:
        logger.error(f"[{session_id}] Error: {e}", exc_info=True)
    finally:
        try:
            if relay:
                await relay.close()  # first, so the next call waits for the model server
        finally:
            _call_active = False
        if limits:
            await limits.close()
        if tracker:
            await tracker.flush()
        if transcript:
            await transcript.close()
        try:
            await websocket.close()
        except Exception:
            pass
