# Pre-flight readiness

Scanned: MLX model server tickets (setup script, server, run script, docs, live call). Checked 2026-12-21 on the owner's Mac.

## Credentials

- [✓] Weights source: `kp-forks/personaplex-7b-v1` (ungated mirror, no token needed, `MLX_WEIGHTS_REPO` in `setup-duplex.sh`). Chosen by the owner on 2026-12-21 because NVIDIA's gated repo has not granted access. Builders stub the download.
- `HF_TOKEN` is optional (rate limits). When set, it goes in the environment. Never in a comment, a log or a command line.

## Tools

- [✓] `gh` authenticated (Victor1890)
- [✓] `uv` 0.11.24, Python 3.12 available through `uv`
- [✓] `git` 2.56.0, `curl`, `shasum`, `bash` 5.3
- [✓] `cmake` 4.5.2 (only the removed moshi.cpp Metal path needed it)
- [✓] Backend baseline: `uv run pytest` 44 passed. `ruff check .` shows 2 known E402 errors in `tests/test_relay.py`, and `mypy app` shows 16 import errors. Both existed before this work.
- No NVIDIA tools needed on a Mac.

## Environment

- [✓] Apple M4 Pro, 24 GB unified memory
- [✓] Free disk: 46 GB. The live-call card needs about 20 GB (17 GB weights plus venv).
- [✓] Hugging Face and GitHub reachable (Acelogic repo and the `kp-forks` mirror return 200)

## Watch during the run

- One model server at a time: the relay and the model server each allow one call.
- The setup branch clones and downloads real files. Builders must stub `git`, `curl` and `uv` in tests and never download weights.
- The live-call card needs the owner to speak to Eimy for 15 minutes.
