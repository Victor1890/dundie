# AGENTS.md

Context for AI coding agents working in `duplex/`, the PersonaPlex model server for macOS.

The Linux server is `server-duplex-rust/`.

Setup, platforms and the env/port/voice contract: `README.md`. Do not copy them here or to `backend/`.

## Rules

- NEVER read `.env`; key names live in `.env.example`.
- Keep `MLX_SHA` and every file sha256 pinned.
- Change upstream code with a patch file in `mlx/patches/`, never in the cache.
- `scripts/load-env.sh` parses env files and never sources them.
- Scripts must run under macOS `/bin/bash` 3.2.
- The Rust and MLX servers speak one TCP protocol. Change both together with the backend relay.
- Tests stay hermetic: no weights.

## Commands

```bash
scripts/setup-duplex.sh    # venv + weights
scripts/run-duplex.sh      # server on 127.0.0.1:4100
venv/bin/python scripts/talk.py  # talk to the server (starts it if down), no backend
uv run pytest              # one test imports the backend relay from ../backend/app
uv run ruff check . && uv run ruff format .
```

## Layout

```
duplex/
├── scripts/       setup-duplex.sh, run-duplex.sh, load-env.sh, talk.py
├── mlx/           model server (server.py) and patches/
├── venv/          model server venv, built by setup (.venv/ is for tests and lint)
└── tests/         script, protocol and MLX server tests
```

## Documentation hygiene

If you change behavior that is documented, update `README.md` and this file in the same change.
