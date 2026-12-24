# Dundie model server (macOS)

PersonaPlex, full duplex, on `127.0.0.1:4100`. The [backend](../backend/README.md) relays each call to it.

- It runs personaplex-mlx ([ADR 0003](../docs/adr/0003-mlx-model-server-on-apple-silicon.md), proposed).
- Linux uses [`server-duplex-rust/`](../server-duplex-rust/README.md) instead.

## Platform requirements

Apple Silicon (arm64), `uv`, `git`, `curl`, about 17 GB of disk.

## Setup

```bash
# from the duplex/ directory
scripts/setup-duplex.sh
```

- It builds a Python 3.12 venv in `venv/` (rebuilt on each run) and downloads weights from the ungated mirror `kp-forks/personaplex-7b-v1`.
- Every download is checked against a pinned sha256.
- The weights are under the NVIDIA Open Model License. This repo does not redistribute them.

## Run

```bash
# from the duplex/ directory
scripts/run-duplex.sh
```

The server holds one conversation at a time.

## Talk to it without the backend

```bash
# from the duplex/ directory; Ctrl-C hangs up
venv/bin/python scripts/talk.py
```

- It uses the running server. If none is up, it starts one and stops it after the call.
- It uses the echo cancellation built into macOS, so the model does not hear itself on speakers. That also removes other sound the Mac plays.
- It prints the model's words, and `[late: ...]` when the call falls 400 ms behind.
- `--port`, `--voice` and `--prompt` change the call. Settings come from flags or your shell only.

## Env, port and voice contract

The backend and both model servers must agree on these. This table is the only copy.
"Duplex scripts" are the setup and run scripts here and in `server-duplex-rust/`.

| Variable | Read by | Default | Meaning |
| --- | --- | --- | --- |
| `DUPLEX_PORT` | backend, `run-duplex.sh` | `4100` | Server port. Same value on both sides |
| `DUPLEX_VOICE` | backend, `run-duplex.sh` | `VARF0` | Voice name. The backend sends it when a call starts |
| `DUPLEX_HOST` | backend | `127.0.0.1` | Address the backend connects to |
| `DUPLEX_HOME` | duplex scripts | `.cache/dundie-duplex` in the server's folder | Models and weights |
| `DUPLEX_MLX_VENV` | duplex scripts | `duplex/venv` | macOS only. Python 3.12 venv of the MLX server |
| `HF_TOKEN` | `setup-duplex.sh` | unset | Optional. Helps with Hugging Face rate limits |
| `DUNDIE_ENV_FILE` | duplex scripts | `.env` in the server's folder | Env file to load |

- Each server's scripts read the `.env` in its own folder (copy `.env.example`). The backend reads `backend/.env`.
- A changed port or voice goes in the server's file and the backend's.
- The server's env file is parsed, never sourced. A variable set in your shell wins.
- `HF_TOKEN` goes to `curl` on stdin, never as an argument.

## Cache

The cache moved from `backend/duplex/.cache/` to `duplex/.cache/`. Reusing the old cache is not supported.

- Re-run `scripts/setup-duplex.sh`.
- To skip the download, first move only `mlx/weights/` from the old `dundie-duplex/` to the new one.

## Test

```bash
# from the duplex/ directory
uv run pytest          # no weights needed
uv run ruff check .
```

The wire protocol is in [the spec](../docs/specs/personaplex-integration.md), section 4.
