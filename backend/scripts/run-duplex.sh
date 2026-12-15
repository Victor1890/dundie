#!/usr/bin/env bash
# Start the model server on 127.0.0.1:$DUPLEX_PORT (default 4100). Run setup-duplex.sh first.
# Spec: docs/specs/personaplex-integration.md section 4.
set -euo pipefail

BACKEND_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DUPLEX_HOME="${DUPLEX_HOME:-${XDG_CACHE_HOME:-$HOME/.cache}/dundie-duplex}"
DUPLEX_PORT="${DUPLEX_PORT:-4100}"
SERVER="$DUPLEX_HOME/server/duplex-server"
SRC="$DUPLEX_HOME/src"

die() { echo "ERROR: $*" >&2; exit 1; }

command -v nvidia-smi >/dev/null && nvidia-smi -L >/dev/null 2>&1 || die "no NVIDIA GPU found. The model server needs one."
[[ -x "$SERVER" ]] || die "$SERVER is missing. Run backend/scripts/setup-duplex.sh first."
[[ -f "$DUPLEX_HOME/models/personaplex-7b-v1-q4_k-GGUF/model-q4_k.gguf" ]] || die "model files are missing in $DUPLEX_HOME/models. Run backend/scripts/setup-duplex.sh first."

export LD_LIBRARY_PATH="$SRC/ggml/build/src:$SRC/ggml/build/src/ggml-cuda:$SRC/moshi.cpp/build/bin${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
exec "$SERVER" --model-dir "$DUPLEX_HOME/models" --port "$DUPLEX_PORT" "$@"
