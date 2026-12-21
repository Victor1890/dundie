---
status: proposed
---

# Run PersonaPlex on Apple Silicon through a small MLX model server

Dundie gains a second model server for macOS: a small MLX server that speaks the relay's existing TCP protocol on `127.0.0.1:4100`.
It wraps a pinned `Acelogic/personaplex-mlx` and runs in its own venv, so the backend keeps no PyTorch.
The patched moshi.cpp server from ADR 0001 stays the Linux and NVIDIA path, and the Mac path becomes supported only after a 15-minute live call passes.

## Considered Options

- moshi.cpp on Metal: builds and runs, but measured 0.38 fps against the 12.5 fps floor on an M4 Pro, with no known fix.
- Remote NVIDIA machine: no code needed, because `DUPLEX_HOST` and `DUPLEX_PORT` already point the relay at it. Kept as the documented fallback.
- Relay speaks the MLX port's WebSocket directly: changes the relay and its tests for one platform.
- Vendor the MLX code into the repo: pinned clone plus patches matches how moshi.cpp is pinned.

## Consequences

- MLX measured 13.2 fps end to end on an M4 Pro (76 ms per 80 ms frame), 11 GB footprint, with faster-whisper running. The margin is about 5 percent and the input was noise.
- The MLX port sends no text and takes no prompt over its socket, so the new server must add `TEXT` frames and the `start` prompt.
- The port needs a patch for a hard-coded weights path and for `weights_only=True` voice loading, and it needs Python 3.12 and `websockets`.
- Weights come from the ungated mirror `kp-forks/personaplex-7b-v1` by default. `PERSONAPLEX_WEIGHTS_REPO` can point at the gated `nvidia/personaplex-7b-v1`, which needs `HF_TOKEN`. Both are checked against pinned sha256 values.
- `setup-duplex.sh` and `run-duplex.sh` gain a macOS branch. The CUDA path is unchanged.
- The Mac line in ADR 0001 ("Mac is not in this release") no longer holds once this ADR is accepted.
- If the live call fails, the remote NVIDIA machine becomes the supported Mac route and this ADR is superseded.

Decisions and measurements: https://github.com/Victor1890/dundie/issues/129
