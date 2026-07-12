"""Auth REST endpoints — register + login."""

from __future__ import annotations

import logging
import re
import uuid

import bcrypt
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from auth.jwt import create_jwt
from config import AppConfig, get_config
from db.database import get_db
from db.models import User

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/auth", tags=["auth"])

_PASSWORD_RE = re.compile(r".{8,}")


def _get_config() -> AppConfig:
    """Cached config — avoids re-reading env on every request."""
    return get_config()


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    jwt: str
    user_uuid: str


@router.post("/register", response_model=TokenResponse)
async def register(
    req: RegisterRequest,
    db: AsyncSession = Depends(get_db),
    config: AppConfig = Depends(_get_config),
):
    """Create a new user and return a JWT."""
    if not _PASSWORD_RE.match(req.password):
        raise HTTPException(400, "password must be at least 8 characters")

    existing = await db.execute(select(User).where(User.email == req.email))
    if existing.scalar_one_or_none():
        raise HTTPException(409, "email already registered")

    password_hash = bcrypt.hashpw(req.password.encode(), bcrypt.gensalt()).decode()
    user = User(
        uuid=str(uuid.uuid4()),
        email=req.email,
        password_hash=password_hash,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)

    token = create_jwt(user.uuid, config.jwt_secret)
    logger.info(f"User registered: {req.email}")
    return TokenResponse(jwt=token, user_uuid=user.uuid)


@router.post("/login", response_model=TokenResponse)
async def login(
    req: LoginRequest,
    db: AsyncSession = Depends(get_db),
    config: AppConfig = Depends(_get_config),
):
    """Authenticate an existing user and return a JWT."""
    result = await db.execute(select(User).where(User.email == req.email))
    user = result.scalar_one_or_none()

    if not user or not bcrypt.checkpw(req.password.encode(), user.password_hash.encode()):
        raise HTTPException(401, "invalid email or password")

    token = create_jwt(user.uuid, config.jwt_secret)
    logger.info(f"User logged in: {req.email}")
    return TokenResponse(jwt=token, user_uuid=user.uuid)
