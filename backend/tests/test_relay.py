"""Relay tests against a fake model server (no GPU, no model)."""

import asyncio
import json
from pathlib import Path

import pytest
from call.relay import (
    AUDIO,
    BUSY,
    END,
    FRAME_BYTES,
    READY,
    START,
    TEXT,
    DuplexError,
    DuplexRelay,
    RelayCallbacks,
    _frame,
    _read_frame,
)
from config import DuplexConfig


def run(coro):
    # asyncio.run would unset the current loop and break older tests that call get_event_loop().
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


class FakeServer:
    def __init__(self, reply=READY, ready_delay=0.0):
        self.reply, self.ready_delay = reply, ready_delay
        self.frames: list[tuple[float, int, bytes]] = []
        self.closed = asyncio.Event()
        self.writer = None

    async def handle(self, r, w):
        self.writer = w
        loop = asyncio.get_running_loop()
        try:
            while True:
                kind, payload = await _read_frame(r)
                self.frames.append((loop.time(), kind, payload))
                if kind == START:
                    await asyncio.sleep(self.ready_delay)
                    w.write(_frame(self.reply, b"" if self.reply == READY else b"busy"))
                    await w.drain()
                    if self.reply != READY:
                        break
                if kind == END:
                    break
        except (asyncio.IncompleteReadError, ConnectionError):
            pass
        w.close()
        self.closed.set()


async def run_with(server, body, **cfg):
    srv = await asyncio.start_server(server.handle, "127.0.0.1", 0)
    port = srv.sockets[0].getsockname()[1]
    got = {"audio": [], "text": [], "over": 0, "end": []}

    async def on_audio(b): got["audio"].append(b)
    async def on_text(t): got["text"].append(t)
    async def on_over(): got["over"] += 1
    async def on_end(r): got["end"].append(r)

    relay = DuplexRelay(
        DuplexConfig(port=port, connect_retry_s=0.01, **cfg), "prompt B",
        RelayCallbacks(on_audio, on_text, on_over, on_end),
    )
    try:
        await body(relay, server, got)
    finally:
        await relay.close()
        srv.close()
        await srv.wait_closed()


def audio_frames(server):
    return [(t, p) for t, k, p in server.frames if k == AUDIO]


def test_start_carries_voice_and_prompt_and_reslices_to_80ms_frames():
    async def body(relay, server, got):
        await relay.start()
        start = next(p for _, k, p in server.frames if k == START)
        assert json.loads(start) == {"voice": "VARF0", "prompt": "prompt B"}
        relay.feed(bytes([1]) * 4096 * 4)  # one 4096-sample browser chunk
        await asyncio.sleep(0.3)
        frames = audio_frames(server)
        assert all(len(p) == FRAME_BYTES for _, p in frames)
        assert sum(1 for _, p in frames if p[0] == 1) == 2  # 4096 samples = 2 whole frames

    run(run_with(FakeServer(), body))


def test_silence_clock_sends_zero_frames_every_80ms():
    async def body(relay, server, got):
        await relay.start()
        await asyncio.sleep(0.5)
        frames = audio_frames(server)
        assert len(frames) >= 5
        assert all(p == bytes(FRAME_BYTES) for _, p in frames)
        gaps = [b[0] - a[0] for a, b in zip(frames, frames[1:])]
        assert 0.07 < sum(gaps) / len(gaps) < 0.09

    run(run_with(FakeServer(), body))


def test_ready_waits_for_model_and_output_passes_through():
    async def body(relay, server, got):
        t0 = asyncio.get_running_loop().time()
        await relay.start()
        assert asyncio.get_running_loop().time() - t0 >= 0.2  # not before READY
        server.writer.write(_frame(AUDIO, b"\x01\x02\x03\x04") + _frame(TEXT, b"hi"))
        await server.writer.drain()
        await asyncio.sleep(0.1)
        assert got["audio"] == [b"\x01\x02\x03\x04"] and got["text"] == ["hi"]

    run(run_with(FakeServer(ready_delay=0.25), body))


def test_overflow_drops_oldest_beyond_400ms():
    async def body(relay, server, got):
        assert relay.feed(bytes(4 * 9600)) is True
        assert relay.feed(bytes(4)) is False

    run(run_with(FakeServer(), body))


def test_busy_raises_duplex_error():
    async def body(relay, server, got):
        with pytest.raises(DuplexError) as e:
            await relay.start()
        assert e.value.busy

    run(run_with(FakeServer(reply=BUSY), body))


def test_close_sends_end_and_server_disconnect_is_reported():
    async def body(relay, server, got):
        await relay.start()
        server.writer.close()
        await asyncio.sleep(0.2)
        assert got["end"]

    run(run_with(FakeServer(), body))

    async def body2(relay, server, got):
        await relay.start()
        await relay.close()
        await asyncio.wait_for(server.closed.wait(), 2)
        assert any(k == END for _, k, _ in server.frames)

    run(run_with(FakeServer(), body2))


def test_unreachable_server_gives_clear_error():
    async def go():
        relay = DuplexRelay(
            DuplexConfig(port=1, connect_retries=2, connect_retry_s=0.01), "p",
            RelayCallbacks(None, None, None, None),  # type: ignore[arg-type]
        )
        with pytest.raises(DuplexError, match="cannot reach"):
            await relay.start()

    run(go())


def test_default_prompt_file_is_found_from_any_working_directory(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    prompt = Path(DuplexConfig().prompt_file)
    assert prompt.is_absolute()
    assert prompt.read_text(encoding="utf-8").strip()


# --- Eimy's words: speaking flag and utterances (issue #32) ---

import struct

from call.relay import UtteranceTracker, output_level


def _frame_of(value: float) -> bytes:
    return struct.pack("<1920f", *([value] * 1920))


def test_output_level_is_rms_of_float32_samples():
    assert output_level(_frame_of(0.0)) == 0.0
    assert abs(output_level(_frame_of(0.5)) - 0.5) < 1e-6


def test_speaking_follows_loudness_with_a_short_hang():
    async def go():
        flips = []

        async def on_speaking(v): flips.append(v)
        async def on_utt(t): pass

        tr = UtteranceTracker(on_speaking, on_utt)
        await tr.audio(_frame_of(0.0))
        await tr.audio(_frame_of(0.3))
        await tr.audio(_frame_of(0.3))
        await tr.audio(_frame_of(0.0))
        await tr.audio(_frame_of(0.0))
        assert flips == [True]  # still inside the hang
        await tr.audio(_frame_of(0.0))
        assert flips == [True, False]

    run(go())


def test_utterance_ends_after_quiet_and_joins_word_pieces_once():
    async def go():
        done = []

        async def on_speaking(v): pass
        async def on_utt(t): done.append(t)

        tr = UtteranceTracker(on_speaking, on_utt, quiet_s=0.05)
        for w in (" Hel", "lo", ",", " ", "friend", "."):
            tr.text(w)
            await asyncio.sleep(0.02)
        assert done == []  # words keep arriving, so the utterance stays open
        await asyncio.sleep(0.12)
        assert done == ["Hello, friend."]
        tr.text(" ")
        await asyncio.sleep(0.12)
        assert done == ["Hello, friend."]  # a lone space is no utterance
        tr.text("Next")
        await asyncio.sleep(0.12)
        assert done == ["Hello, friend.", "Next"]

    run(go())


def test_flush_ends_an_open_utterance_and_empty_flush_does_nothing():
    async def go():
        done = []

        async def on_speaking(v): pass
        async def on_utt(t): done.append(t)

        tr = UtteranceTracker(on_speaking, on_utt, quiet_s=10)
        await tr.flush()
        assert done == []
        tr.text("Bye")
        await tr.flush()
        assert done == ["Bye"]
        await tr.flush()
        assert done == ["Bye"]

    run(go())


def test_feed_drops_input_older_than_400ms_and_reports_overload():
    from call.relay import MAX_BUFFER_BYTES

    relay = DuplexRelay(
        DuplexConfig(), "prompt B",
        RelayCallbacks(None, None, None, None),
    )
    assert relay.feed(bytes(MAX_BUFFER_BYTES)) is True
    assert relay.feed(bytes(FRAME_BYTES)) is False
    assert len(relay._buf) == MAX_BUFFER_BYTES
