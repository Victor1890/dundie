"""AuthService — create_jwt, verify_token (Cookie), get_user_logged."""

from __future__ import annotations

import logging

import jwt
from fastapi import Depends, HTTPException, Security, status
from pydantic import BaseModel

from common.security import auth_cookie_scheme
from config import AppConfig, get_config
from db.models import User
from domains.users.repository import UserRepository
from domains.users.service import get_user_service

logger = logging.getLogger(__name__)


class TokenPayload(BaseModel):
    sub: str


class AuthService:
    @staticmethod
    def create_jwt(user_uuid: str, config: AppConfig) -> str:
        from datetime import datetime, timedelta, timezone

        payload = {
            "sub": user_uuid,
            "exp": datetime.now(timezone.utc) + timedelta(hours=24),
        }
        return jwt.encode(payload, config.jwt_secret, algorithm="HS256")

    @staticmethod
    def verify_token(
        auth_token: str | None = Security(auth_cookie_scheme),
        config: AppConfig = Depends(get_config),
    ) -> dict:
        if not auth_token:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="missing auth_token cookie",
            )
        try:
            payload = jwt.decode(auth_token, config.jwt_secret, algorithms=["HS256"])
        except jwt.InvalidTokenError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="invalid or expired token",
            )
        return payload

    @staticmethod
    async def get_user_logged(
        token_payload: dict = Depends(verify_token),
        user_service: UserRepository = Depends(get_user_service),
    ) -> User:
        user_uuid = token_payload.get("sub")
        if not user_uuid:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="missing sub claim",
            )
        user = await user_service.get_by_uuid(user_uuid)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="user not found",
            )
        return user
