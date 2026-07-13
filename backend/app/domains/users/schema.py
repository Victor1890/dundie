"""Users domain — schemas, service, repository."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class RegisterRequest(BaseModel):
    email: EmailStr = Field(...)
    password: str = Field(..., min_length=8)

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [{"email": "user@example.com", "password": "supersecret123"}]
        }
    )


class LoginRequest(BaseModel):
    email: EmailStr = Field(...)
    password: str = Field(...)

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [{"email": "user@example.com", "password": "supersecret123"}]
        }
    )


class TokenResponse(BaseModel):
    jwt: str = Field(...)
    user_uuid: str = Field(...)

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "jwt": "eyJhbGciOiJIUzI1NiIs...",
                    "user_uuid": "550e8400-e29b-41d4-a716-446655440000",
                }
            ]
        }
    )


class UserResponse(BaseModel):
    """Schema for /auth/me — mirrors psm shape, dundie fields only."""

    uuid: str = Field(...)
    email: EmailStr = Field(...)
    createdAt: datetime = Field(...)
    lastLoginAt: Optional[datetime] = Field(default=None)

    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "examples": [
                {
                    "uuid": "550e8400-e29b-41d4-a716-446655440000",
                    "email": "user@example.com",
                    "createdAt": "2026-07-10T12:00:00Z",
                    "lastLoginAt": "2026-07-10T12:00:00Z",
                }
            ]
        },
    )
