"""MLX model server protocol, tested against a fake engine (no MLX, no model)."""

import asyncio
import functools
import importlib.util
import json
import struct
from pathlib import Path
from types import SimpleNamespace

import pytest

SERVER = Path(__file__).resolve().parents[1] / "mlx" / "server.py"
spec = importlib.util.spec_from_file_location("duplex_mlx_server", SERVER)
assert spec and spec.loader
srv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(srv)

START, AUDIO, END, READY, TEXT, BUSY, ERROR = 1, 2, 3, 4, 5, 6, 7
WORDS = {10: " hello", 11: " world"}


class FakeEngine:
    def __init__(self, tokens=()):
        self.tokens = list(tokens)
        self.started: list[tuple[str, str]] = []
        self.steps = 0
        self.resets = 0

    def start(self, voice, prompt):
        self.started.append((voice, prompt))

    def step(self, frame):
        self.steps += 1
        token = self.tokens.pop(0) if self.tokens else 3
        return struct.pack("<1920f", *([0.5] * 1920)), token

    def piece(self, token):
        return WORDS[token]

    def reset(self):
        self.resets += 1


def frame(kind, payload=b""):
    return bytes([kind]) + len(payload).to_bytes(4, "big") + payload


async def read_frame(reader):
    head = await asyncio.wait_for(reader.readexactly(5), 2)
    return head[0], await reader.readexactly(int.from_bytes(head[1:], "big"))


START_FRAME = frame(START, json.dumps({"voice": "VARF0", "prompt": "Be Eimy."}).encode())
PCM = bytes(1920 * 4)


def case(fn):
    """Run an async test on its own loop; `run(engine)` serves on a free port."""

    @functools.wraps(fn)
    def wrapper():
        servers = []

        async def run(engine):
            server = await srv.serve(engine, "127.0.0.1", 0)
            servers.append(server)
            return server.sockets[0].getsockname()[1]

        async def main():
            try:
                await fn(run)
            finally:
                await asyncio.sleep(0.05)  # let handlers close their sockets
                for server in servers:
                    server.close()
                    await server.wait_closed()

        loop = asyncio.new_event_loop()
        try:
            loop.run_until_complete(main())
        finally:
            loop.close()

    del wrapper.__wrapped__  # keep pytest from reading `run` as a fixture
    return wrapper


async def connect(port):
    return await asyncio.open_connection("127.0.0.1", port)


@case
async def test_start_replays_prompt_once_then_ready(run):
    engine = FakeEngine()
    port = await run(engine)
    r, w = await connect(port)
    w.write(START_FRAME)
    assert await read_frame(r) == (READY, b"")
    assert engine.started == [("VARF0", "Be Eimy.")]
    w.close()


@case
async def test_each_audio_frame_yields_one_audio_frame(run):
    port = await run(FakeEngine())
    r, w = await connect(port)
    w.write(START_FRAME)
    await read_frame(r)
    for _ in range(3):
        w.write(frame(AUDIO, PCM))
        kind, payload = await read_frame(r)
        assert kind == AUDIO
        assert len(payload) == 1920 * 4
    w.close()


@case
async def test_words_become_text_frames_pad_and_special_do_not(run):
    port = await run(FakeEngine([3, 0, 1, 2, 10, 3, 11]))
    r, w = await connect(port)
    w.write(START_FRAME)
    await read_frame(r)
    seen = []
    for _ in range(7):
        w.write(frame(AUDIO, PCM))
        seen.append((await read_frame(r))[0])
        # a TEXT frame, if any, follows its AUDIO frame
        try:
            kind, payload = await asyncio.wait_for(read_frame(r), 0.05)
            seen.append((kind, payload))
        except asyncio.TimeoutError:
            pass
    assert [s for s in seen if isinstance(s, tuple)] == [(TEXT, b" hello"), (TEXT, b" world")]
    w.close()


@case
async def test_second_connection_gets_busy_and_probe_gets_busy(run):
    port = await run(FakeEngine())
    r1, w1 = await connect(port)
    w1.write(START_FRAME)
    await read_frame(r1)
    r2, w2 = await connect(port)
    assert (await read_frame(r2))[0] == BUSY
    w2.close()
    w1.close()


@case
async def test_idle_probe_sees_neither_busy_nor_error_and_frees_the_slot(run):
    engine = FakeEngine()
    port = await run(engine)
    r, w = await connect(port)
    with pytest.raises(asyncio.TimeoutError):  # a free server waits for START
        await asyncio.wait_for(r.readexactly(1), 0.2)
    w.close()
    await asyncio.sleep(0.05)
    r, w = await connect(port)
    w.write(START_FRAME)
    assert (await read_frame(r))[0] == READY
    assert engine.resets == 0  # the probe never started the engine
    w.close()


@case
async def test_end_resets_engine_and_next_call_works(run):
    engine = FakeEngine()
    port = await run(engine)
    r, w = await connect(port)
    w.write(START_FRAME)
    await read_frame(r)
    w.write(frame(END))
    await asyncio.sleep(0.1)
    assert engine.resets == 1
    w.close()
    r, w = await connect(port)
    w.write(START_FRAME)
    assert (await read_frame(r))[0] == READY
    w.close()


@case
async def test_closed_socket_resets_engine(run):
    engine = FakeEngine()
    port = await run(engine)
    r, w = await connect(port)
    w.write(START_FRAME)
    await read_frame(r)
    w.close()
    await asyncio.sleep(0.1)
    assert engine.resets == 1


@case
async def test_engine_failure_on_start_sends_error_and_frees_slot(run):
    engine = FakeEngine()

    def boom(voice, prompt):
        raise RuntimeError("unknown voice")

    engine.start = boom
    port = await run(engine)
    r, w = await connect(port)
    w.write(START_FRAME)
    kind, payload = await read_frame(r)
    assert kind == ERROR and b"unknown voice" in payload
    w.close()
    await asyncio.sleep(0.05)
    r, w = await connect(port)
    w.write(START_FRAME)
    assert (await read_frame(r))[0] == ERROR  # slot is free again, not BUSY
    w.close()


@case
async def test_relay_probe_reads_up_when_free_and_busy_when_in_use(run):
    from call.relay import probe_model_server
    from config import DuplexConfig

    port = await run(FakeEngine())
    cfg = DuplexConfig(port=port)
    assert await probe_model_server(cfg) == "up"
    await asyncio.sleep(0.05)  # the probe's slot frees on disconnect
    r, w = await connect(port)
    w.write(START_FRAME)
    await read_frame(r)
    assert await probe_model_server(cfg) == "busy"
    w.close()


@case
async def test_start_without_prompt_sends_error_and_resets_nothing(run):
    engine = FakeEngine()
    port = await run(engine)
    r, w = await connect(port)
    w.write(frame(START, json.dumps({"voice": "VARF0"}).encode()))
    assert (await read_frame(r))[0] == ERROR
    await asyncio.sleep(0.05)
    assert engine.started == [] and engine.resets == 0
    w.close()


@case
async def test_wrong_size_audio_frame_is_skipped_not_stepped(run):
    engine = FakeEngine()
    port = await run(engine)
    r, w = await connect(port)
    w.write(START_FRAME)
    await read_frame(r)
    w.write(frame(AUDIO, b"\0" * 10))
    w.write(frame(AUDIO, PCM))
    assert (await read_frame(r))[0] == AUDIO
    assert engine.steps == 1
    w.close()


def test_start_keeps_the_prompt_and_the_last_60_seconds(monkeypatch):
    kv = [SimpleNamespace(offset=0, keep=0, max_size=3000) for _ in range(2)]
    model = SimpleNamespace(transformer_cache=[SimpleNamespace(self_attn=c) for c in kv])

    def load_voice_prompt(voice, prompt):
        for c in kv:
            c.offset = len(prompt)

    engine = object.__new__(srv.MlxEngine)  # skip __init__: it loads the model
    engine._port = SimpleNamespace(MODEL=model, load_voice_prompt=load_voice_prompt)
    monkeypatch.setattr(engine, "_begin_call", lambda: None)
    monkeypatch.setattr(engine, "_new_codec", object)

    for size in (125, 90):  # a second call with another prompt gets its own limits
        engine.start("VARF0", "x" * size)
        assert [(c.keep, c.max_size) for c in kv] == [(size, size + 750)] * 2


def test_codec_is_new_per_call_and_renewed_before_it_runs_out(monkeypatch):
    def build_now(build):
        future = srv.Future()
        future.set_result(build())
        return future

    engine = object.__new__(srv.MlxEngine)  # skip __init__: it loads the model
    engine._port = SimpleNamespace(
        MODEL=SimpleNamespace(transformer_cache=[]), load_voice_prompt=lambda voice, prompt: None
    )
    engine._codec_pool = SimpleNamespace(submit=build_now)
    monkeypatch.setattr(engine, "_begin_call", lambda: None)
    monkeypatch.setattr(engine, "_new_codec", object)

    engine.start("VARF0", "x")
    first = engine._port.MIMI
    used = [engine._codec() for _ in range(11_250)]  # a 15-minute call
    assert max(used.count(c) for c in set(used)) < 4096
    engine.start("VARF0", "x")
    assert engine._port.MIMI not in {first, *used}
