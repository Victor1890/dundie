"""Tests for POST /auth/register — transaction rollback + 409 propagation."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest
from common.exceptions import register_exception_handlers
from db.database import get_db
from domains.auth.router import _get_config, public_route
from domains.users.repository import UserRepository
from fastapi import FastAPI
from fastapi.testclient import TestClient


def _build_app(db_mock: MagicMock) -> FastAPI:
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(public_route, prefix="/api/v1")

    async def _override_db():
        yield db_mock

    app.dependency_overrides[get_db] = _override_db
    config = MagicMock()
    config.jwt_secret = "test-secret-32-bytes-long-aaaaa"
    app.dependency_overrides[_get_config] = lambda: config
    return app


@pytest.fixture
def db_mock():
    m = AsyncMock()
    m.commit = AsyncMock()
    m.rollback = AsyncMock()
    m.flush = AsyncMock()
    return m


def test_register_409_on_duplicate_email(db_mock, monkeypatch):
    """409 (not 500) when email already registered — previously swallowed by bare except."""
    async def _existing_email(self, email):
        return MagicMock()

    monkeypatch.setattr(UserRepository, "get_by_email", _existing_email)

    app = _build_app(db_mock)
    client = TestClient(app)
    resp = client.post(
        "/api/v1/auth/register",
        json={"email": "dup@test.com", "password": "secret1234"},
    )
    assert resp.status_code == 409
    body = resp.json()
    assert body["error"]["code"] == "CONFLICT"
    db_mock.rollback.assert_awaited_once()
    db_mock.commit.assert_not_awaited()


def test_register_commits_on_success(db_mock, monkeypatch):
    """Happy path — commit called exactly once, no rollback."""
    async def _no_existing(self, email):
        return None

    monkeypatch.setattr(UserRepository, "get_by_email", _no_existing)

    app = _build_app(db_mock)
    client = TestClient(app)
    resp = client.post(
        "/api/v1/auth/register",
        json={"email": "new@test.com", "password": "secret1234"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert "jwt" in body
    assert body["user_uuid"]
    db_mock.commit.assert_awaited_once()
    db_mock.rollback.assert_not_awaited()


def test_register_rollback_on_db_error(db_mock, monkeypatch):
    """DB error after insert — rollback called, commit never reached."""
    async def _no_existing(self, email):
        return None

    async def _boom(self, user):
        raise RuntimeError("db connection lost")

    monkeypatch.setattr(UserRepository, "get_by_email", _no_existing)
    monkeypatch.setattr(UserRepository, "create", _boom)

    app = _build_app(db_mock)
    client = TestClient(app, raise_server_exceptions=False)
    resp = client.post(
        "/api/v1/auth/register",
        json={"email": "fail@test.com", "password": "secret1234"},
    )
    assert resp.status_code == 500
    db_mock.rollback.assert_awaited_once()
    db_mock.commit.assert_not_awaited()
