"""API router aggregator — public routes only."""

from domains.session.router import route as session_route
from fastapi import APIRouter

api_router = APIRouter(prefix="/api", tags=["api"])
api_router.include_router(session_route)
