"""Session ORM model."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from db.models.base import Base

if TYPE_CHECKING:
    from db.models.message import Message
    from db.models.user import User


class Session(Base):
    __tablename__ = "sessions"

    uuid: Mapped[str] = mapped_column(String(255), unique=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"))
    status: Mapped[str] = mapped_column(String(20), default="active")
    closed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    user: Mapped[User] = relationship(back_populates="sessions", lazy="selectin")
    messages: Mapped[list[Message]] = relationship(back_populates="session", lazy="selectin")
