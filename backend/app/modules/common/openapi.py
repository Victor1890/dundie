"""Custom OpenAPI schema configuration."""

from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi


def custom_openapi(app: FastAPI):
    """Custom OpenAPI schema that removes default 422 validation error responses.

    Only removes the default Pydantic validation error format (with "detail" array),
    preserving any custom 422 responses that might be defined.

    Args:
        app: FastAPI application instance

    Returns:
        OpenAPI schema dictionary
    """
    if app.openapi_schema:
        return app.openapi_schema

    openapi_schema = get_openapi(
        title=app.title,
        version=app.version,
        description=app.description,
        routes=app.routes,
    )

    # Remove default 422 validation error from all paths
    # Only remove if it matches the default Pydantic format
    for path_data in openapi_schema.get("paths", {}).values():
        for method_data in path_data.values():
            if isinstance(method_data, dict) and "responses" in method_data:
                responses = method_data["responses"]
                if "422" in responses:
                    response_422 = responses["422"]
                    # Check if this is the default Pydantic validation error format
                    # Default format has "content" with "application/json" and a schema
                    # that references "ValidationError" or has "detail" field
                    is_default_pydantic = False

                    if "content" in response_422:
                        content = response_422["content"]
                        if "application/json" in content:
                            json_content = content["application/json"]
                            # Check if it's the default Pydantic format
                            # Default format typically has a schema with "detail" or references ValidationError
                            if "schema" in json_content:
                                schema = json_content["schema"]
                                # Check for default Pydantic validation error indicators
                                if (
                                    "$ref" in schema
                                    and "ValidationError" in schema.get("$ref", "")
                                ) or (
                                    "properties" in schema
                                    and "detail" in schema.get("properties", {})
                                ):
                                    is_default_pydantic = True

                    # Only remove if it's the default Pydantic format
                    if is_default_pydantic:
                        responses.pop("422", None)

    app.openapi_schema = openapi_schema
    return app.openapi_schema
