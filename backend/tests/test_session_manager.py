"""Tests for SessionManager."""

from __future__ import annotations

from domains.session.manager import SessionManager


def test_pop_meta_returns_registered_id_once():
    sm = SessionManager()
    sm.register("a", session_db_id=7)
    assert sm.pop_meta("a").session_db_id == 7
    assert sm.pop_meta("a").session_db_id is None


def test_pop_meta_unknown_session_is_empty():
    assert SessionManager().pop_meta("nope").session_db_id is None
