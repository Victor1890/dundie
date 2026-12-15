"""Session domain router — REST POST /sessions + WS /ws/transcriptions."""

from __future__ import annotations

import logging
import time
from datetime import datetime

from common.swagger.responses import COMMON_GET_ERROR_RESPONSES
from config import get_config
from core.call_limits import CallLimits
from core.duplex import DuplexError, DuplexRelay, RelayCallbacks, UtteranceTracker
from core.transcript import LearnerTranscript
from core.transcript import transcribe_cpu as _transcribe
from domains.session.repository import save_message
from domains.session.service import SessionResponse, get_session_manager
from domains.session.service import create_session as create_session_service
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from models import (
    AssistantText,
    CallEnded,
    CallWarning,
    CallWarningCleared,
    ErrorCode,
    ErrorMessage,
    FullResponse,
    FullTranscription,
    Overloaded,
    SessionReady,
    Speaking,
)

logger = logging.getLogger(__name__)

# REST routes — included in api_router (api/routes.py)
route = APIRouter(prefix="/sessions", tags=["session"])

# WS routes — mounted directly in main.py
ws_router = APIRouter()


@route.post(
    "",
    response_model=SessionResponse,
    summary="Create a new session",
    description=(
        "Create a new session. Returns session_id to use when connecting to /ws/transcriptions."
    ),
    responses={
        **COMMON_GET_ERROR_RESPONSES,
    },
)
async def create_session() -> SessionResponse:
    """Create a new session.

    Returns the session_id to use when connecting to /ws/transcriptions.
    """
    return await create_session_service()


_call_active = False  # one call at a time, like the model server


def call_active() -> bool:
    """True while this process relays a call."""
    return _call_active


def _read_prompt(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        return f.read().strip()


@ws_router.websocket("/ws/transcriptions")
async def ws_endpoint_transcription(websocket: WebSocket):
    """Relay browser audio to the model server and Emma's audio back."""
    global _call_active
    await websocket.accept()

    session_id = websocket.query_params.get("session_id")
    if not session_id:
        await websocket.close(code=4400, reason="missing session_id query param")
        return

    t0 = time.perf_counter()

    def ms() -> float:
        return (time.perf_counter() - t0) * 1000

    async def send_error(message: str, retryable: bool) -> None:
        await websocket.send_json(
            ErrorMessage(
                code=ErrorCode.INTERNAL_ERROR, message=message, retryable=retryable, latency_ms=ms()
            ).model_dump()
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
    session_db_id = get_session_manager().pop_meta(session_id).session_db_id
    try:

        async def on_speaking(speaking: bool) -> None:
            await websocket.send_json(Speaking(speaking=speaking).model_dump())

        async def on_utterance(text: str) -> None:
            if session_db_id is not None:
                await save_message(session_db_id, "assistant", text)
            try:
                await websocket.send_json(FullResponse(text=text, latency_ms=ms()).model_dump())
            except Exception:  # call already over; the message is saved
                pass

        tracker = UtteranceTracker(on_speaking, on_utterance)

        async def on_learner_text(text: str, confidence: float, started: datetime) -> None:
            if session_db_id is not None:
                await save_message(
                    session_db_id, "user", text, confidence=confidence, created_at=started
                )
            try:
                await websocket.send_json(
                    FullTranscription(
                        text=text, confidence=confidence, latency_ms=ms()
                    ).model_dump()
                )
            except Exception:  # call already over; the message is saved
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
        transcript = LearnerTranscript(
            on_learner_text, lambda a: _transcribe(a), on_speech=limits.speech
        )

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
            _read_prompt(cfg.prompt_file),
            RelayCallbacks(on_audio, on_text, on_overloaded, on_end),
        )
        try:
            await relay.start()
        except DuplexError as e:
            logger.error(f"[{session_id}] Model server: {e}")
            await send_error("busy" if e.busy else str(e), e.busy)
            return
        # session_ready only once the model is ready (about 5 to 6 s)
        await websocket.send_json(SessionReady(session_id=session_id, latency_ms=ms()).model_dump())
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
        _call_active = False
        if limits:
            await limits.close()
        if tracker:
            await tracker.flush()
        if relay:
            await relay.close()
        if transcript:
            await transcript.close()
        try:
            await websocket.close()
        except Exception:
            pass
