from fastapi import FastAPI

from app.modules.health.routes import router as health_router
from app.modules.ws.routes import router as ws_router

routers = [
    health_router,
    ws_router,
]


def include_routers(app: FastAPI):
    """
    Include all routers in the FastAPI app.
    """
    for router in routers:
        app.include_router(router)
