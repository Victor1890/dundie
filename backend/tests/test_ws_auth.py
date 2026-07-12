"""Tests for SessionManager one-session-per-user lock."""

from __future__ import annotations

from config import get_config
from domains.session.manager import SessionManager


def test_get_active_by_user_returns_session():
    """get_active_by_user returns session_id when user has active session."""
    mgr = SessionManager(get_config())

    mgr.create(
        "sess-1",
        user_uuid="user-1",
        session_db_id=None,
    )
    assert mgr.get_active_by_user("user-1") == "sess-1"


def test_get_active_by_user_returns_none():
    """get_active_by_user returns None when user has no active session."""
    mgr = SessionManager(get_config())
    assert mgr.get_active_by_user("nonexistent") is None


def test_remove_clears_user_active():
    """remove() clears the user_active reverse index."""
    mgr = SessionManager(get_config())
    mgr.create("sess-1", user_uuid="user-1", session_db_id=None)
    assert mgr.get_active_by_user("user-1") == "sess-1"

    mgr.remove("sess-1")
    assert mgr.get_active_by_user("user-1") is None


def test_reconnect_from_grace_restores_user_active():
    """Reconnecting from grace pool restores the reverse index."""
    mgr = SessionManager(get_config())
    handler = mgr.create("sess-1", user_uuid="user-1", session_db_id=None)
    mgr.remove("sess-1")
    assert mgr.get_active_by_user("user-1") is None

    handler2 = mgr.create("sess-1", user_uuid="user-1", session_db_id=None)
    assert handler2 is handler
    assert mgr.get_active_by_user("user-1") == "sess-1"
