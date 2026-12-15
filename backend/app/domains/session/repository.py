"""Session repository — DB helpers for persisting sessions and turn messages."""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from db.database import get_db
from db.models import Message, Session
from sqlalchemy import select

logger = logging.getLogger(__name__)


async def create_db_session(session_id: str) -> int | None:
    """Create a Session row in DB. Returns session DB id, or None on failure."""
    try:
        async for db in get_db():
            session = Session(uuid=session_id, status="active")
            db.add(session)
            await db.commit()
            await db.refresh(session)
            return session.id
        return None
    except Exception:
        logger.exception("Failed to create DB session")
        return None


async def save_message(
    session_db_id: int,
    role: str,
    content: str,
    confidence: float | None = None,
    latency_ms: float | None = None,
    created_at: datetime | None = None,
) -> None:
    """Insert a Message row. Fire-and-forget — logs on failure, never raises."""
    try:
        async for db in get_db():
            msg = Message(
                session_id=session_db_id,
                role=role,
                content=content,
                confidence=confidence,
                latency_ms=latency_ms,
            )
            if created_at is not None:
                msg.created_at = created_at
            db.add(msg)
            await db.commit()
            return
    except Exception:
        logger.exception(f"Failed to save {role} message for session_db_id={session_db_id}")


async def close_db_session(session_db_id: int) -> None:
    """Mark session as closed. Fire-and-forget."""
    try:
        async for db in get_db():
            result = await db.execute(select(Session).where(Session.id == session_db_id))
            session = result.scalar_one_or_none()
            if session:
                session.status = "closed"
                session.closed_at = datetime.now(timezone.utc)
                await db.commit()
    except Exception:
        logger.exception(f"Failed to close session_db_id={session_db_id}")
