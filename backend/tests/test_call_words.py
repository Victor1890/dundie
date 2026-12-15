"""Emma's words reach the browser and the history (issue #32), with a fake relay."""

from __future__ import annotations

import struct
from unittest.mock import AsyncMock, MagicMock, patch

from domains.session import router as session_router
from fastapi import FastAPI
from fastapi.testclient import TestClient


class FakeRelay:
    def __init__(self, cfg, prompt, callbacks):
        self.cb = callbacks

    async def start(self):
        await self.cb.on_text("Hello")
        await self.cb.on_text("there")
        await self.cb.on_audio(struct.pack("<1920f", *([0.3] * 1920)))

    def feed(self, data):
        return True

    async def close(self):
        pass


def test_words_speaking_and_full_response_reach_browser_and_history():
    app = FastAPI()
    app.include_router(session_router.ws_router)
    mgr = MagicMock()
    mgr.pop_meta.return_value = MagicMock(session_db_id=7)
    save = AsyncMock()

    with (
        patch.object(session_router, "DuplexRelay", FakeRelay),
        patch.object(session_router, "get_session_manager", return_value=mgr),
        patch.object(session_router, "save_message", save),
        patch.object(session_router, "_read_prompt", return_value="p"),
    ):
        with TestClient(app).websocket_connect("/ws/transcriptions?session_id=s1") as ws:
            seen = []
            for _ in range(5):
                m = ws.receive()
                seen.append(m.get("bytes") or m.get("text"))
            ws.close()

    texts = [s for s in seen if isinstance(s, str)]
    assert any('"assistant_text"' in t and "Hello" in t for t in texts)
    assert any('"speaking"' in t and "true" in t for t in texts)
    save.assert_awaited_once_with(7, "assistant", "Hello there")
