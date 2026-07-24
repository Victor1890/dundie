"""API router aggregator — public + private, mirrors psm app/api/routes.py."""

from domains.auth.router import private_route as auth_private_route
from domains.auth.router import public_route as auth_public_route
from domains.auth.service import AuthService
from domains.session.router import private_route as session_private_route
from fastapi import APIRouter, Depends

public_router = APIRouter(prefix="/api", tags=["public"])
private_router = APIRouter(
    prefix="/api",
    tags=["private"],
    dependencies=[Depends(AuthService.verify_token)],
)

public_router.include_router(auth_public_route)
private_router.include_router(auth_private_route)
private_router.include_router(session_private_route)
