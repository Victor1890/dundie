"""Async database engine and session helpers."""

from __future__ import annotations

import logging
from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

logger = logging.getLogger(__name__)

_engine = None
_session_factory = None


def create_engine(db_path: str):
    """Create an async engine for SQLite."""
    global _engine, _session_factory
    _engine = create_async_engine(
        f"sqlite+aiosqlite:///{db_path}",
        echo=False,
        connect_args={"check_same_thread": False},
    )
    _session_factory = async_sessionmaker(_engine, expire_on_commit=False)
    return _engine


async def init_db(engine) -> None:
    """Create all tables if they don't exist."""
    from db.models import Base

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database tables created")


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Yield an async session, auto-closing on exit."""
    if _session_factory is None:
        raise RuntimeError("Database not initialized — call create_engine first")
    async with _session_factory() as session:
        yield session
