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

## duplex move (map #151, tickets #157, #158, #159)

Scanned 2026-12-22 on the owner's Linux machine (x86_64).

### Credentials

- None. No ticket downloads weights; tests stub `git`, `curl` and `uv`.

### Tools

- [✓] `gh` authenticated (Victor1890)
- [✓] `uv`, `g++` and `cmake` installed (the g++ protocol test runs here)
- [✓] `ruff` runs through `uv run ruff` in each project (not on PATH, and not needed there).

### Environment

- Baseline before the move, Linux: `backend` `uv run pytest` shows 83 passed and 3 failed. The three failures are `test_setup_duplex.py` macOS voice tests whose stubbed PATH has no `gzip`. `ruff check .` shows 2 known E402 errors and `mypy app` shows 16 known import errors. The move must add no new failure.

### Watch during the run

- #157 is over the 400-line cap by design and is human-merged. Do not split it, and do not auto-merge it.
- #158 and #159 start only after #157 closes.
- #157 was partly merged in #160 (2026-12-23). The rest goes on a fresh branch from `main`.

### Lint 2026-12-23

- [✓] Env example files: #157 and #158 edit them, and a hook plus auto mode blocked the last builder. Accepted by the owner on 2026-12-23: builders may edit `backend/.env.example` and create `duplex/.env.example`. No real env file is read or edited.
