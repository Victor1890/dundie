"""Users service + FastAPI deps."""

from __future__ import annotations

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from db.database import get_db
from domains.users.repository import UserRepository


async def get_user_service(
    db: AsyncSession = Depends(get_db),
) -> UserRepository:
    """FastAPI dep — yields a UserRepository bound to the request's DB session."""
    return UserRepository(db)
