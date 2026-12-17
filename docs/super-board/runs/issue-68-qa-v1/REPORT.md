# QA v1 issue #68
- AC1 pass: app/common holds only __init__.py and exceptions/; no swagger, openapi.py, schemas. grep for swagger/common.schemas/common.openapi in app and tests finds nothing.
- AC2 pass: TestClient GET /api/version 404; GET /health returns status and model_server. Covered by tests/test_health.py.
- AC3 partial: `uv run pytest` 48 passed. `ruff check .` 2 errors (E402 tests/test_duplex_relay.py:184,186) and `mypy app` 15 errors, all import-not-found or untyped libs in untouched files. origin/staging baseline: ruff 2 errors, mypy 19 errors. Branch adds none.
- Test gaps: none High.
