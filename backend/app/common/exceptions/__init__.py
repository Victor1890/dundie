"""Common exception handlers — registers global handlers on the FastAPI app."""

from __future__ import annotations

from typing import Any

from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException


def register_exception_handlers(app: Any) -> None:
    """Register global exception handlers on the FastAPI app."""
    from common.exceptions.handlers import (
        generic_exception_handler,
        http_exception_handler,
        validation_error_handler,
    )

    app.add_exception_handler(HTTPException, http_exception_handler)  # type: ignore[arg-type]
    app.add_exception_handler(RequestValidationError, validation_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(Exception, generic_exception_handler)  # type: ignore[arg-type]
