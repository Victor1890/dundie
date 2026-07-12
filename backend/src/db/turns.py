"""DB helpers for persisting sessions and turn messages."""

from __future__ import annotations

import logging

from sqlalchemy import select

from db.database import get_db
from db.models import Message, Session, User

logger = logging.getLogger(__name__)


async def create_db_session(session_id: str, user_uuid: str) -> int | None:
    """Create a Session row in DB. Returns session DB id, or None on failure."""
    try:
        async for db in get_db():
            result = await db.execute(select(User).where(User.uuid == user_uuid))
            user = result.scalar_one_or_none()
            if user is None:
                logger.warning(f"User {user_uuid[:8]}... not found, skipping session persist")
                return None

            session = Session(uuid=session_id, user_id=user.id, status="active")
            db.add(session)
            await db.commit()
            await db.refresh(session)
            return session.id
        return None  # mypy: get_db() always yields once, but be explicit
    except Exception:
        logger.exception("Failed to create DB session")
        return None


async def save_message(
    session_db_id: int,
    role: str,
    content: str,
    confidence: float | None = None,
    latency_ms: float | None = None,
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
            db.add(msg)
            await db.commit()
            return
    except Exception:
        logger.exception(f"Failed to save {role} message for session_db_id={session_db_id}")


async def close_db_session(session_db_id: int) -> None:
    """Mark session as closed. Fire-and-forget."""
    from datetime import datetime, timezone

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
