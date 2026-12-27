"""One whole call: browser WebSocket, the real relay and a fake model server on TCP."""

import asyncio
import contextlib
import socket
import struct
import threading
import time

import pytest
from call import router as call_router
from call.relay import AUDIO, BUSY, END, READY, START, _frame
from fastapi.testclient import TestClient
from main import app

MIC = struct.pack("<1920f", *([0.01] * 1920))  # too quiet to start a transcription
EIMY = struct.pack("<1920f", *([0.3] * 1920))


def _read(model: socket.socket) -> tuple[int, bytes] | None:
    """The next frame the relay sent, or None when it closed the connection."""
    head = model.recv(5, socket.MSG_WAITALL)
    if not head:
        return None
    size = int.from_bytes(head[1:], "big")
    return head[0], model.recv(size, socket.MSG_WAITALL) if size else b""


def _assert_cleaned_up(client: TestClient) -> None:
    def left() -> list[str]:
        coros = [t.get_coro() for t in asyncio.all_tasks()]
        return [c.__qualname__ for c in coros if "/app/call/" in c.cr_code.co_filename]

    end = time.monotonic() + 3
    while (call_router._call_active or client.portal.call(left)) and time.monotonic() < end:
        time.sleep(0.02)
    assert client.portal.call(left) == []
    assert call_router._call_active is False


@pytest.fixture
def call(monkeypatch):
    """A live call: the client, the browser's socket and the model server's socket."""
    with socket.create_server(("127.0.0.1", 0)) as listener, TestClient(app) as client:
        listener.settimeout(5)
        monkeypatch.setenv("DUPLEX_HOST", "127.0.0.1")
        monkeypatch.setenv("DUPLEX_PORT", str(listener.getsockname()[1]))
        with client.websocket_connect("/ws/transcriptions") as browser:
            model, _ = listener.accept()
            with model:
                model.settimeout(5)
                assert _read(model)[0] == START
                model.sendall(_frame(READY))
                assert browser.receive_json()["type"] == "session_ready"
                yield client, browser, model


def test_audio_goes_both_ways(call):
    _, browser, model = call
    browser.send_bytes(MIC)
    sent = [_read(model) for _ in range(10)]  # silence until the microphone frame arrives
    assert (AUDIO, MIC) in sent
    model.sendall(_frame(AUDIO, EIMY))
    assert browser.receive()["bytes"] == EIMY


def test_browser_disconnect_ends_the_conversation_and_cleans_up(call):
    client, browser, model = call
    browser.close()
    frames = [_read(model)]
    while frames[-1][0] != END and len(frames) < 50:  # never closed: silence for ever
        frames.append(_read(model))
    assert frames[-1] == (END, b"")
    model.close()  # the relay waits for this, so the next call does not get busy
    _assert_cleaned_up(client)


def test_model_server_disconnect_tells_the_browser_and_cleans_up(call):
    client, browser, model = call
    model.close()
    assert browser.receive_json()["type"] == "error"
    assert browser.receive()["type"] == "websocket.close"
    browser.close()  # a real browser answers the close; TestClient does not
    _assert_cleaned_up(client)


def test_retry_works_after_leaving_while_the_model_loads(monkeypatch):
    """Like the real one, this model server cannot stop loading: it says busy until it is done."""
    loading, done = threading.Event(), threading.Event()
    slot = threading.Lock()

    def serve(model: socket.socket) -> None:
        with model:
            model.settimeout(5)
            if not slot.acquire(blocking=False):
                model.sendall(_frame(BUSY))
                return
            with contextlib.suppress(OSError):
                _read(model)
                loading.set()
                done.wait(5)
                model.sendall(_frame(READY))
                while (frame := _read(model)) and frame[0] != END:
                    pass
        slot.release()

    def accept(listener: socket.socket) -> None:
        with contextlib.suppress(OSError):  # the test closed the listener
            while True:
                threading.Thread(target=serve, args=listener.accept()[:1], daemon=True).start()

    with socket.create_server(("127.0.0.1", 0)) as listener, TestClient(app) as client:
        threading.Thread(target=accept, args=(listener,), daemon=True).start()
        monkeypatch.setenv("DUPLEX_HOST", "127.0.0.1")
        monkeypatch.setenv("DUPLEX_PORT", str(listener.getsockname()[1]))
        with client.websocket_connect("/ws/transcriptions") as first:
            assert loading.wait(5)
            first.close()
            end = time.monotonic() + 3
            while call_router._call_active and time.monotonic() < end:
                time.sleep(0.02)
            assert call_router._call_active is False  # freed before the model has loaded
            with client.websocket_connect("/ws/transcriptions") as second:
                threading.Timer(0.3, done.set).start()
                assert second.receive_json()["type"] == "session_ready"
                second.close()
                _assert_cleaned_up(client)
