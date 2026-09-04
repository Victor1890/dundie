"""Async database engine and session helpers."""

from __future__ import annotations

import logging
from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

logger = logging.getLogger(__name__)


class Database:
    """Encapsulates async engine and session factory."""

    def __init__(self, db_path: str) -> None:
        self._engine = create_async_engine(
            f"sqlite+aiosqlite:///{db_path}",
            echo=False,
            connect_args={"check_same_thread": False},
        )
        self._session_factory = async_sessionmaker(
            self._engine, expire_on_commit=False
        )

    async def init(self) -> None:
        """Create all tables if they don't exist."""
        from db.models import Base

        async with self._engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        logger.info("Database tables created")

    async def get_session(self) -> AsyncGenerator[AsyncSession, None]:
        """Yield an async session, auto-closing on exit."""
        async with self._session_factory() as session:
            yield session

    @property
    def engine(self):
        return self._engine


_db: Database | None = None


def create_engine(db_path: str) -> Database:
    """Create and store a Database instance. Returns the Database."""
    global _db
    _db = Database(db_path)
    return _db


async def init_db(db: Database) -> None:
    """Create all tables if they don't exist."""
    await db.init()


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Yield an async session, auto-closing on exit."""
    if _db is None:
        raise RuntimeError("Database not initialized — call create_engine first")
    async for session in _db.get_session():
        yield session
