"""Tests for SessionService.create_session — happy path + one-session lock."""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from domains.session.service import SessionService


def test_create_session_returns_response():
    """create_session returns SessionResponse with session_id and status."""
    with patch(
        "domains.session.service.create_db_session",
        new_callable=AsyncMock,
        return_value=1,
    ) as mock_create_db:
        with patch("domains.session.service.get_session_manager") as mock_get_mgr:
            mgr = MagicMock()
            mgr.get_active_by_user.return_value = None
            mgr.create.return_value = MagicMock()
            mock_get_mgr.return_value = mgr

            result = asyncio.run(SessionService.create_session("user-1"))

            assert result.session_id  # UUID string
            assert result.status == "active"
            mock_create_db.assert_called_once()


def test_create_session_rejects_duplicate_user():
    """create_session raises 409 if user already has active session."""
    from fastapi import HTTPException

    with patch("domains.session.service.get_session_manager") as mock_get_mgr:
        mgr = MagicMock()
        mgr.get_active_by_user.return_value = "existing-session-id"
        mock_get_mgr.return_value = mgr

        with pytest.raises(HTTPException) as exc_info:
            asyncio.run(SessionService.create_session("user-1"))

        assert exc_info.value.status_code == 409
