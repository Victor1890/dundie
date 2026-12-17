# QA v1 · issue #60 · head 585146d

| AC | Result | Evidence |
|---|---|---|
| 1 grep grammar/core.llm/conversation in backend/app | ✅ | Only `duplex.py:186` docstring and teacher prompt text (`emma.txt`, `emma-duplex.txt`). No code, config, import or env var. |
| 2 pytest, ruff, mypy | ✅ no regression | pytest 54 passed. ruff 2 E402 in `tests/test_duplex_relay.py`, same on staging. mypy 35 errors vs 41 on staging. |
| 3 call works over /ws/transcriptions | ✅ | `test_duplex_relay.py` 13 passed; `test_call_words.py`, `test_learner_transcript.py` open `/ws/transcriptions`. |

Dangling-name grep (LLMConfig, GrammarConfig, validate_config, GrammarInsight, GrammarSuggestion, env vars): none. `ErrorCode.LLM_ERROR/LLM_TIMEOUT` remain in `models.py`; out of the issue's scope.
Test gaps: none. Deletion-only change; existing relay tests cover the surviving path.
