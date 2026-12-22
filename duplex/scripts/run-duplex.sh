#!/usr/bin/env bash
# Start the model server on 127.0.0.1:$DUPLEX_PORT (default 4100). Run setup-duplex.sh first.
# Linux runs the CUDA server; macOS (Darwin) runs the MLX server from backend/duplex/mlx.
# Spec: docs/specs/personaplex-integration.md section 4.
set -euo pipefail

BACKEND_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# backend/.env fills in what the shell has not set (DUNDIE_ENV_FILE overrides the path).
source "$BACKEND_DIR/scripts/load-env.sh"
load_env_file "${DUNDIE_ENV_FILE:-$BACKEND_DIR/.env}"
DUPLEX_HOME="${DUPLEX_HOME:-$BACKEND_DIR/duplex/.cache/dundie-duplex}"
DUPLEX_PORT="${DUPLEX_PORT:-4100}"
SERVER="$DUPLEX_HOME/server/duplex-server"
SRC="$DUPLEX_HOME/src"

die() { echo "ERROR: $*" >&2; exit 1; }

run_mlx() {
    local mlx="$DUPLEX_HOME/mlx" python f
    python="$mlx/venv/bin/python"
    [[ -x "$python" ]] || die "$python is missing. Run backend/scripts/setup-duplex.sh first."
    for f in model.safetensors tokenizer-e351c8d8-checkpoint125.safetensors tokenizer_spm_32k_3.model; do
        [[ -f "$mlx/weights/$f" ]] || die "$mlx/weights/$f is missing. Run backend/scripts/setup-duplex.sh first."
    done
    local voice="${DUPLEX_VOICE:-VARF0}"
    [[ -f "$mlx/weights/voices_cpu/$voice.pt" ]] || die "$mlx/weights/voices_cpu/$voice.pt is missing. Run backend/scripts/setup-duplex.sh first."
    export PERSONAPLEX_WEIGHTS_DIR="$mlx/weights" PERSONAPLEX_SRC="$mlx/src"
    exec "$python" "$BACKEND_DIR/duplex/mlx/server.py" --port "$DUPLEX_PORT" "$@"
}

[[ "$(uname)" == Darwin ]] && run_mlx "$@"

command -v nvidia-smi >/dev/null && nvidia-smi -L >/dev/null 2>&1 || die "no NVIDIA GPU found. The model server needs one."
[[ -x "$SERVER" ]] || die "$SERVER is missing. Run backend/scripts/setup-duplex.sh first."
[[ -f "$DUPLEX_HOME/models/personaplex-7b-v1-q4_k-GGUF/model-q4_k.gguf" ]] || die "model files are missing in $DUPLEX_HOME/models. Run backend/scripts/setup-duplex.sh first."

export LD_LIBRARY_PATH="$SRC/ggml/build/src:$SRC/ggml/build/src/ggml-cuda:$SRC/moshi.cpp/build/bin${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
exec "$SERVER" --model-dir "$DUPLEX_HOME/models" --port "$DUPLEX_PORT" "$@"
