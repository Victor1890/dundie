# QA v1 · issue 69 · head 8bfc6ec

- AC1: `backend/app/common/` absent (ls: No such file). No leftover `common` or `register_exception_handlers` refs in `app/` or `tests/`. Frontend only reads `error.message` as a client-side fallback; no REST endpoint left to return the envelope. PASS.
- AC2: `uv run pytest` 44 passed. `ruff check .` 2 errors (E402 in tests/test_duplex_relay.py), identical on base. `mypy app` 13 errors on branch vs 41 on base (staging), all import-not-found, none new. PASS (no new failures; red baseline pre-existing).
- Test gaps (not written): none High. Deleted handler has no remaining caller.
