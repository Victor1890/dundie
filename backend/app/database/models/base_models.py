from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import Column, DateTime, Integer, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.ext.declarative import declarative_base

Base = declarative_base()


def utcnow():
    return datetime.now(timezone.utc)


class BaseModel(Base):
    """
    Base model class that provides common fields and methods for all database models.
    
    Attributes:
        id: Primary key integer ID
        uuid: UUID field for unique identifier
        created_at: Timestamp when the record was created
        updated_at: Timestamp when the record was last updated
        deleted_at: Timestamp when the record was soft-deleted (nullable)
    """
    __abstract__ = True

    id = Column(Integer, primary_key=True, nullable=False)
    uuid = Column(UUID(as_uuid=True), default=uuid4, unique=True, index=True)

    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )
    deleted_at = Column(DateTime(timezone=True), nullable=True, index=True)

    def soft_delete(self):
        """Mark the record as deleted without removing it."""
        self.deleted_at = utcnow()

    def restore(self):
        """Restore the record by removing deleted_at flag."""
        self.deleted_at = None
