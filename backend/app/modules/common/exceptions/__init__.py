from fastapi import FastAPI
from fastapi.exceptions import HTTPException

from app.modules.common.exceptions.handlers import http_exception_handler


def register_exception_handlers(app: FastAPI):
    """Registers exception handlers for the FastAPI app."""
    app.add_exception_handler(HTTPException, http_exception_handler)
