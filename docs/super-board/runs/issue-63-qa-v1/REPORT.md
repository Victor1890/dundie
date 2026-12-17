# QA v1 issue #63 (head 6fb304b)
- AC1: `backend/app/` = `__init__.py __main__.py call/ config.py health/ main.py prompts/ py.typed`; no domains/core/common/db/api. No stale `domains.`/`app.core` imports.
- AC2: no pyjwt/bcrypt in pyproject.toml or uv.lock; `pydantic[email]` gone from pyproject. uv.lock keeps email-validator as a transitive dep of `fastapi[standard]` / fastapi-cloud-cli.
- AC3: `uv run pytest` 44 passed (origin/staging base: same files, renames only, 0 tests removed). `ruff check .` 2 E402 in tests/test_relay.py; `mypy app` 16 import-not-found errors (pre-existing; the diff touches only import paths).
- AC4: `uv run python -m app` starts; `GET /health` -> 200 `{"status":"degraded","model_server":"down"}`.
