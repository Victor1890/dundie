# QA v1 issue 67 (head 33f9439)
- AC1: grep sqlalchemy|aiosqlite|db_path in backend/ (excl .venv): only CHANGELOG.md (history). uv.lock: 0 hits. PASS
- AC2: tests/test_ws_session_id.py:55 POST /api/sessions == 404. PASS
- AC3: tests/test_ws_session_id.py:58 second connection gets busy. PASS
- AC4: pytest 55 passed. ruff 2 E402 (tests/test_duplex_relay.py), mypy 19 errors; staging has ruff 2, mypy 41. No new lint errors. PARTIAL (pre-existing)
Test gaps: none High. No app code or tests added by QA.
