"""Custom OpenAPI schema — strips default Pydantic 422 schema noise."""

from __future__ import annotations

from typing import Any

from fastapi.openapi.utils import get_openapi


def custom_openapi(app: Any) -> dict:
    """Build a custom OpenAPI schema that removes Pydantic's default 422 noise."""
    if app.openapi_schema:
        return app.openapi_schema

    # Build schema directly from routes — avoids infinite recursion
    # (app.openapi is overridden with this function in main.py).
    schema = get_openapi(
        title=app.title,
        version=app.version,
        openapi_version=app.openapi_version,
        description=app.description,
        routes=app.routes,
    )

    # Remove default Pydantic ValidationError schema reference
    if "components" in schema and "schemas" in schema["components"]:
        schema["components"]["schemas"].pop("HTTPValidationError", None)
        schema["components"]["schemas"].pop("ValidationError", None)
        schema["components"]["schemas"].pop("ValidationErrorLocItem", None)

    # Remove the reference from the paths
    for path_data in schema.get("paths", {}).values():
        for operation in path_data.values():
            if not isinstance(operation, dict):
                continue
            for response in operation.get("responses", {}).values():
                if not isinstance(response, dict):
                    continue
                for content in response.get("content", {}).values():
                    if not isinstance(content, dict):
                        continue
                    schema_ref = content.get("schema", {}).get("$ref", "")
                    if schema_ref and "ValidationError" in schema_ref:
                        del content["schema"]

    app.openapi_schema = schema
    return app.openapi_schema
