"""Learner utterances: detection by volume, one-running-one-waiting queue (issue #33)."""

from __future__ import annotations

import asyncio
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import numpy as np
from core.transcript import (
    MAX_UTTERANCE_SAMPLES,
    QUIET_SAMPLES,
    LearnerTranscript,
    UtteranceDetector,
)
from domains.session import router as session_router
from fastapi import FastAPI
from fastapi.testclient import TestClient

CHUNK = 4096


def loud(n: int = CHUNK) -> bytes:
    return np.full(n, 0.3, dtype="<f4").tobytes()


def quiet(n: int = CHUNK) -> bytes:
    return bytes(n * 4)


def run(coro):
    return asyncio.new_event_loop().run_until_complete(coro)


def test_utterance_ends_after_700ms_of_quiet():
    out = []
    d = UtteranceDetector(lambda audio, started: out.append(audio))
    d.feed(loud())
    d.feed(loud())
    for _ in range(QUIET_SAMPLES // CHUNK):  # 16384 < 16800: not yet
        d.feed(quiet())
    assert out == []
    d.feed(quiet())  # crosses 700 ms
    assert len(out) == 1
    assert len(out[0]) == 2 * CHUNK + (QUIET_SAMPLES // CHUNK + 1) * CHUNK


def test_utterance_ends_at_20_seconds_and_next_one_starts():
    out = []
    d = UtteranceDetector(lambda audio, started: out.append(audio))
    for _ in range(MAX_UTTERANCE_SAMPLES // CHUNK + 1):
        d.feed(loud())
    assert len(out) == 1
    assert len(out[0]) >= MAX_UTTERANCE_SAMPLES
    d.feed(loud())
    d.feed(quiet(QUIET_SAMPLES))
    assert len(out) == 2


def test_silence_alone_makes_no_utterance():
    out = []
    d = UtteranceDetector(lambda audio, started: out.append(audio))
    for _ in range(50):
        d.feed(quiet())
    assert out == []


def test_one_runs_one_waits_older_dropped_and_clock_keeps_running():
    async def go():
        gate = asyncio.Event()
        done: list[str] = []
        started: list[str] = []

        def slow(audio: np.ndarray) -> tuple[str, float]:
            started.append("x")
            return "t", 1.0

        async def on_text(text, conf, at):
            done.append(text)

        t = LearnerTranscript(on_text, transcribe=lambda a: slow(a))

        async def gated(fn, *a):
            await gate.wait()
            return fn(*a)

        with patch("core.transcript.asyncio.to_thread", gated):
            for _ in range(4):  # 4 utterances while the first is stuck
                t._submit(np.zeros(10, dtype="f4"), datetime.now())
                await asyncio.sleep(0)
            # the audio clock: feed returns at once while transcription is blocked
            t.feed(loud())
            assert len(started) == 0
            gate.set()
            await t.close()
        assert len(started) == 2  # one ran, one waited; two dropped

    run(go())


class FakeRelay:
    def __init__(self, cfg, prompt, callbacks):
        pass

    async def start(self):
        pass

    def feed(self, data):
        return True

    async def close(self):
        pass


def test_transcript_reaches_browser_and_is_saved_with_start_time():
    app = FastAPI()
    app.include_router(session_router.ws_router)
    mgr = MagicMock()
    mgr.pop_meta.return_value = MagicMock(session_db_id=7)
    save = AsyncMock()

    def fake_transcribe(audio):
        return "I goed home", 0.9

    with (
        patch.object(session_router, "DuplexRelay", FakeRelay),
        patch.object(session_router, "get_session_manager", return_value=mgr),
        patch.object(session_router, "save_message", save),
        patch.object(session_router, "_read_prompt", return_value="p"),
        patch.object(session_router, "_transcribe", fake_transcribe),
    ):
        with TestClient(app).websocket_connect("/ws/transcriptions?session_id=s1") as ws:
            assert '"session_ready"' in ws.receive_text()
            ws.send_bytes(loud())
            ws.send_bytes(quiet(QUIET_SAMPLES + CHUNK))
            msg = ws.receive_json()
            ws.close()

    assert msg["type"] == "full_transcription"
    assert msg["text"] == "I goed home"
    args, kwargs = save.await_args
    assert args[:3] == (7, "user", "I goed home")
    assert isinstance(kwargs["created_at"], datetime)
