"""Tests for reconnection support."""

from __future__ import annotations

import time
from unittest.mock import AsyncMock, MagicMock

import pytest

from config import AppConfig
from domains.session.manager import SessionConflictError, SessionManager


def _make_manager(grace_period_s: float = 30.0) -> SessionManager:
    config = AppConfig(reconnect_grace_period_s=grace_period_s)
    return SessionManager(config)


class TestReconnection:
    def test_disconnect_then_reconnect_within_grace(self):
        sm = _make_manager(grace_period_s=30.0)
        h1 = sm.create("s1")
        sm.remove("s1")
        assert sm.grace_pool_count == 1
        h2 = sm.create("s1")
        assert h2 is h1  # same handler reused
        assert sm.active_count == 1
        assert sm.grace_pool_count == 0

    def test_disconnect_then_reconnect_after_grace(self):
        sm = _make_manager(grace_period_s=0.01)  # 10ms
        sm.create("s1")
        sm.remove("s1")
        time.sleep(0.02)  # past grace
        sm._evict_expired()
        h2 = sm.create("s1")
        assert h2 is not None  # new handler
        assert sm.active_count == 1

    def test_active_session_rejected(self):
        sm = _make_manager()
        sm.create("s1")
        with pytest.raises(SessionConflictError):
            sm.create("s1")

    def test_active_session_untouched_after_reject(self):
        sm = _make_manager()
        h1 = sm.create("s1")
        with pytest.raises(SessionConflictError):
            sm.create("s1")
        # Original handler still reachable
        assert sm.get("s1") is h1

    def test_fresh_create_new_session(self):
        sm = _make_manager()
        h1 = sm.create("s1")
        h2 = sm.create("s2")
        assert h1 is not h2
        assert sm.active_count == 2

    def test_remove_then_create_new_id(self):
        sm = _make_manager()
        sm.create("s1")
        sm.remove("s1")
        sm.create("s2")
        assert sm.active_count == 1
        assert sm.get("s1") is None
        assert sm.get("s2") is not None

    def test_active_sessions_includes_close_callback(self):
        sm = _make_manager()
        cb = AsyncMock()
        sm.create("s1", close_callback=cb)
        sessions = sm.active_sessions()
        assert len(sessions) == 1
        assert sessions[0][2] is cb

    def test_reconnect_preserves_handler_state(self):
        sm = _make_manager()
        h1 = sm.create("s1")
        # Simulate some state on the handler
        h1._pipeline = MagicMock()
        sm.remove("s1")
        h2 = sm.create("s1")
        assert h2 is h1
        assert h2._pipeline is not None  # state preserved
