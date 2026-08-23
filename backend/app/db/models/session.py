"""Session ORM model."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from db.models.base import Base
from sqlalchemy import DateTime, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

if TYPE_CHECKING:
    from db.models.message import Message


class Session(Base):
    __tablename__ = "sessions"

    uuid: Mapped[str] = mapped_column(String(255), unique=True)
    status: Mapped[str] = mapped_column(String(20), default="active")
    closed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    messages: Mapped[list[Message]] = relationship(back_populates="session", lazy="selectin")
