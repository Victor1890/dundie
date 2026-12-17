"""/health reports the model server without importing PyTorch."""

import asyncio
import sys

from call.relay import BUSY, _frame, probe_model_server
from config import DuplexConfig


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


def test_call_waits_while_a_probe_holds_the_slot():
    from call import relay as duplex

    async def go():
        duplex._probing = True
        cfg = DuplexConfig(port=1, connect_retries=1, connect_retry_s=0.01)
        task = asyncio.create_task(duplex.DuplexRelay(cfg, "p", None)._connect())
        await asyncio.sleep(0.05)
        waited = not task.done()
        duplex._probing = False
        try:
            await task
        except duplex.DuplexError:
            pass
        return waited

    assert run(go()) is True


def test_api_version_is_gone_and_health_stays():
    from fastapi.testclient import TestClient
    from main import app

    client = TestClient(app)
    assert client.get("/api/version").status_code == 404
    body = client.get("/health").json()
    assert {"status", "model_server"} <= body.keys()
