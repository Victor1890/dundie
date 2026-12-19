# QA issue-38 v1 (PR #49)
- AC1 connecting state until session_ready: index.tsx isConnecting set on start, cleared on session_ready (code read; no browser run)
- AC2 busy: router sends error "busy"; test_duplex_relay busy test; call-errors.test.ts shows text
- AC3 400 ms drop + overloaded: new test_feed_drops_input_older_than_400ms_and_reports_overload
- AC4 /health without torch: tests/test_health.py (5 tests)
- AC5 old messages gone: grep of frontend/src finds none
Backend: 93 passed, 4 failed (test_tts_mlx, needs mlx, macOS only, unrelated). Frontend src: 15 passed. tsc errors only in useSpeechRecognition.ts (not touched by this PR).
