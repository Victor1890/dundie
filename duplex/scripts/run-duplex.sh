#!/usr/bin/env bash
# Start the model server on 127.0.0.1:$DUPLEX_PORT (default 4100). Run setup-duplex.sh first.
# macOS only. Linux uses server-duplex-rust/scripts/run-duplex.sh instead.
# Spec: docs/specs/personaplex-integration.md section 4.
set -euo pipefail

DUPLEX_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# duplex/.env fills in what the shell has not set (DUNDIE_ENV_FILE overrides the path).
source "$DUPLEX_DIR/scripts/load-env.sh"
load_env_file "${DUNDIE_ENV_FILE:-$DUPLEX_DIR/.env}"
DUPLEX_HOME="${DUPLEX_HOME:-$DUPLEX_DIR/.cache/dundie-duplex}"
MLX_VENV="${DUPLEX_MLX_VENV:-$DUPLEX_DIR/venv}"
DUPLEX_PORT="${DUPLEX_PORT:-4100}"

die() { echo "ERROR: $*" >&2; exit 1; }

[[ "$(uname)" == Darwin ]] || die "this server needs macOS. On Linux run server-duplex-rust/scripts/run-duplex.sh."
mlx="$DUPLEX_HOME/mlx"
python="$MLX_VENV/bin/python"
[[ -x "$python" ]] || die "$python is missing. Run duplex/scripts/setup-duplex.sh first."
for f in model.safetensors tokenizer-e351c8d8-checkpoint125.safetensors tokenizer_spm_32k_3.model; do
    [[ -f "$mlx/weights/$f" ]] || die "$mlx/weights/$f is missing. Run duplex/scripts/setup-duplex.sh first."
done
voice="${DUPLEX_VOICE:-VARF0}"
[[ -f "$mlx/weights/voices_cpu/$voice.pt" ]] || die "$mlx/weights/voices_cpu/$voice.pt is missing. Run duplex/scripts/setup-duplex.sh first."
export PERSONAPLEX_WEIGHTS_DIR="$mlx/weights" PERSONAPLEX_SRC="$mlx/src"
exec "$python" "$DUPLEX_DIR/mlx/server.py" --port "$DUPLEX_PORT" "$@"
