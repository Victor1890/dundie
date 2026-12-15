# QA v1 · issue 33
- AC1-AC4: backend tests in `backend/tests/test_learner_transcript.py` pass (5/5), see `pytest.txt`.
- Full backend suite: 81 pass, 4 fail (`test_tts_mlx.py`, no `mlx` on Linux, baseline).
- ruff: 5 errors, none in files this PR changes.
- Not run: real `small.en` model, live call, frontend browser check.
