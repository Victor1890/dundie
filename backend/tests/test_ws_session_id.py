"""The WebSocket generates a session_id when the client sends none (issue #65)."""

from __future__ import annotations

import json
import uuid
from unittest.mock import MagicMock, patch

from domains.session import router as session_router
from fastapi import FastAPI
from fastapi.testclient import TestClient


class FakeRelay:
    def __init__(self, cfg, prompt, callbacks):
        pass

    async def start(self):
        pass

    def feed(self, data):
        return True

    async def close(self):
        pass


def _session_ready(url: str) -> dict:
    app = FastAPI()
    app.include_router(session_router.ws_router)
    mgr = MagicMock()
    mgr.pop_meta.return_value = MagicMock(session_db_id=None)
    with (
        patch.object(session_router, "DuplexRelay", FakeRelay),
        patch.object(session_router, "get_session_manager", return_value=mgr),
        patch.object(session_router, "_read_prompt", return_value="p"),
    ):
        with TestClient(app).websocket_connect(url) as ws:
            msg = json.loads(ws.receive_text())
            ws.close()
    return msg


def test_missing_session_id_gets_a_generated_uuid():
    msg = _session_ready("/ws/transcriptions")
    assert msg["type"] == "session_ready"
    assert str(uuid.UUID(msg["session_id"])) == msg["session_id"]


def test_supplied_session_id_is_echoed():
    msg = _session_ready("/ws/transcriptions?session_id=s1")
    assert msg["session_id"] == "s1"
