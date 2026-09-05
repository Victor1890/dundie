"""Tests for reconnection support."""

from __future__ import annotations

import time
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from config import AppConfig
from domains.session.manager import SessionConflictError, SessionManager


def _make_manager(grace_period_s: float = 30.0) -> SessionManager:
    config = AppConfig(reconnect_grace_period_s=grace_period_s)
    return SessionManager(config)


def _mock_pipeline():
    """Return a mock Pipeline object."""
    return MagicMock()


def _register_and_connect(sm: SessionManager, session_id: str):
    """Register session metadata then connect with mocked pipeline factory."""
    sm.register(session_id)
    on_message = AsyncMock()
    on_audio = AsyncMock()
    with patch("pipeline.build_pipeline", return_value=_mock_pipeline()):
        return sm.connect(session_id, on_message=on_message, on_audio=on_audio)


class TestReconnection:
    def test_disconnect_then_reconnect_within_grace(self):
        sm = _make_manager(grace_period_s=30.0)
        p1 = _register_and_connect(sm, "s1")
        sm.remove("s1")
        assert sm.grace_pool_count == 1
        p2 = _register_and_connect(sm, "s1")
        assert p2 is not p1  # pipeline rebuilt on reconnect
        assert sm.active_count == 1
        assert sm.grace_pool_count == 0

    def test_disconnect_then_reconnect_after_grace(self):
        sm = _make_manager(grace_period_s=0.01)  # 10ms
        _register_and_connect(sm, "s1")
        sm.remove("s1")
        time.sleep(0.02)  # past grace
        sm._evict_expired()
        p2 = _register_and_connect(sm, "s1")
        assert p2 is not None
        assert sm.active_count == 1

    def test_active_session_rejected(self):
        sm = _make_manager()
        _register_and_connect(sm, "s1")
        with pytest.raises(SessionConflictError):
            sm.connect("s1", on_message=AsyncMock(), on_audio=AsyncMock())

    def test_active_session_untouched_after_reject(self):
        sm = _make_manager()
        p1 = _register_and_connect(sm, "s1")
        with pytest.raises(SessionConflictError):
            sm.connect("s1", on_message=AsyncMock(), on_audio=AsyncMock())
        assert sm.get("s1") is p1

    def test_fresh_create_new_session(self):
        sm = _make_manager()
        p1 = _register_and_connect(sm, "s1")
        p2 = _register_and_connect(sm, "s2")
        assert p1 is not p2
        assert sm.active_count == 2

    def test_remove_then_create_new_id(self):
        sm = _make_manager()
        _register_and_connect(sm, "s1")
        sm.remove("s1")
        _register_and_connect(sm, "s2")
        assert sm.active_count == 1
        assert sm.get("s1") is None
        assert sm.get("s2") is not None

    def test_active_sessions_includes_close_callback(self):
        sm = _make_manager()
        sm.register("s1")
        cb = AsyncMock()
        with patch("pipeline.build_pipeline", return_value=_mock_pipeline()):
            sm.connect("s1", on_message=AsyncMock(), on_audio=AsyncMock(), close_callback=cb)
        sessions = sm.active_sessions()
        assert len(sessions) == 1
        assert sessions[0][2] is cb
