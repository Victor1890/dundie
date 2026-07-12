"""Users domain — schemas, service, repository."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    jwt: str
    user_uuid: str


class UserResponse(BaseModel):
    """Schema for /auth/me — mirrors psm shape, dundie fields only."""

    model_config = ConfigDict(from_attributes=True)

    uuid: str
    email: EmailStr
    createdAt: datetime
    lastLoginAt: Optional[datetime] = None
