"""/health reports the model server without importing PyTorch."""

import asyncio
import sys

from config import DuplexConfig
from core.duplex import BUSY, _frame, probe_model_server


def run(coro):
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


async def _serve(reply: bytes | None):
    async def handle(_r, w):
        if reply is not None:
            w.write(reply)
            await w.drain()
        await asyncio.sleep(0.5)
        w.close()

    server = await asyncio.start_server(handle, "127.0.0.1", 0)
    return server, DuplexConfig(host="127.0.0.1", port=server.sockets[0].getsockname()[1])


def test_down_when_nothing_listens():
    assert run(probe_model_server(DuplexConfig(port=1))) == "down"


def test_up_when_server_waits_for_start():
    async def go():
        server, cfg = await _serve(None)
        async with server:
            return await probe_model_server(cfg)

    assert run(go()) == "up"


def test_busy_when_server_answers_busy():
    async def go():
        server, cfg = await _serve(_frame(BUSY))
        async with server:
            return await probe_model_server(cfg)

    assert run(go()) == "busy"


def test_health_route_does_not_import_torch():
    from fastapi.testclient import TestClient
    from main import app

    before = "torch" in sys.modules
    body = TestClient(app).get("/health").json()
    assert body["model_server"] in {"up", "busy", "down"}
    assert "device" not in body
    assert ("torch" in sys.modules) == before
