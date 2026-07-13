"""Auth REST endpoints — register, login, me, logout."""

from __future__ import annotations

import logging
import uuid

import bcrypt
from common.schemas.base import ErrorResponse
from common.swagger.responses import (
    COMMON_ERROR_RESPONSES,
    COMMON_GET_ERROR_RESPONSES,
)
from config import AppConfig, get_config
from db.database import get_db
from db.models import User
from domains.auth.service import AuthService
from domains.users.repository import UserRepository
from domains.users.schema import LoginRequest, RegisterRequest, TokenResponse, UserResponse
from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

public_route = APIRouter(prefix="/auth", tags=["auth"])
private_route = APIRouter(prefix="/auth", tags=["auth"])


def _get_config() -> AppConfig:
    return get_config()


@public_route.post(
    "/register",
    response_model=TokenResponse,
    summary="Register a new user",
    description="Create a new user account and return a JWT in a cookie.",
    responses={
        **COMMON_ERROR_RESPONSES,
        409: {
            "model": ErrorResponse,
            "description": "Email already registered",
            "content": {
                "application/json": {
                    "example": {
                        "error": {
                            "code": "CONFLICT",
                            "message": "Request conflict.",
                            "details": "email already registered",
                        }
                    }
                }
            },
        },
    },
)
async def register(
    req: RegisterRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
    config: AppConfig = Depends(_get_config),
):
    repo = UserRepository(db)
    try:
        existing = await repo.get_by_email(req.email)
        if existing:
            raise HTTPException(409, "email already registered")

        password_hash = bcrypt.hashpw(
            req.password.encode(), bcrypt.gensalt()).decode()
        user = User(
            uuid=str(uuid.uuid4()),
            email=req.email,
            password_hash=password_hash,
        )
        await repo.create(user)  # flush only — caller commits

        token = AuthService.create_jwt(user.uuid, config)
        response.set_cookie(
            "auth_token",
            token,
            httponly=True,
            samesite="lax",
            max_age=24 * 60 * 60,
        )

        await db.commit()
        logger.info(f"User registered: {req.email}")
        return TokenResponse(jwt=token, user_uuid=user.uuid)
    except Exception:
        await db.rollback()
        raise


@public_route.post(
    "/login",
    response_model=TokenResponse,
    summary="Authenticate and get JWT",
    description="Login with email and password. Sets auth_token cookie.",
    responses={
        **COMMON_ERROR_RESPONSES,
        401: {
            "model": ErrorResponse,
            "description": "Invalid credentials",
            "content": {
                "application/json": {
                    "example": {
                        "error": {
                            "code": "UNAUTHENTICATED",
                            "message": "User is not authenticated.",
                            "details": "invalid email or password",
                        }
                    }
                }
            },
        },
    },
)
async def login(
    req: LoginRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
    config: AppConfig = Depends(_get_config),
):
    repo = UserRepository(db)
    user = await repo.get_by_email(req.email)

    if not user or not bcrypt.checkpw(req.password.encode(), user.password_hash.encode()):
        raise HTTPException(401, "invalid email or password")

    token = AuthService.create_jwt(user.uuid, config)
    response.set_cookie(
        "auth_token",
        token,
        httponly=True,
        samesite="lax",
        max_age=24 * 60 * 60,
    )
    logger.info(f"User logged in: {req.email}")
    return TokenResponse(jwt=token, user_uuid=user.uuid)


@private_route.get(
    "/me",
    response_model=UserResponse,
    summary="Get current user",
    description="Returns the authenticated user's profile.",
    responses={**COMMON_GET_ERROR_RESPONSES},
)
async def me(user: User = Depends(AuthService.get_user_logged)) -> UserResponse:
    return UserResponse(
        uuid=user.uuid,
        email=user.email,
        createdAt=user.created_at,
        lastLoginAt=user.updated_at,
    )


@private_route.post(
    "/logout",
    summary="Logout and clear cookie",
    description="Delete the auth_token cookie.",
    responses={**COMMON_GET_ERROR_RESPONSES},
)
async def logout(response: Response):
    response.delete_cookie("auth_token")
    return {"detail": "logged out"}
