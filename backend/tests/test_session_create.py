"""Tests for create_session."""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

from domains.session.service import create_session


def test_create_session_returns_response():
    """create_session returns SessionResponse with session_id and status."""
    with patch(
        "domains.session.service.create_db_session",
        new_callable=AsyncMock,
        return_value=1,
    ) as mock_create_db:
        with patch("domains.session.service.get_session_manager") as mock_get_mgr:
            mgr = MagicMock()
            mgr.create.return_value = MagicMock()
            mock_get_mgr.return_value = mgr

            loop = asyncio.new_event_loop()
            try:
                result = loop.run_until_complete(create_session())
            finally:
                loop.close()

            assert result.session_id  # UUID string
            assert result.status == "active"
            mock_create_db.assert_called_once()
