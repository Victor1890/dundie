#!/usr/bin/env bash
# Start the model server on 127.0.0.1:$DUPLEX_PORT (default 4100). Run setup.sh first.
#   start.sh        the server
#   start.sh talk   a call from the terminal; starts a server when none is up (Linux only)
# Spec: docs/specs/personaplex-integration.md section 4.
set -euo pipefail

SERVER_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# .env fills in what the shell has not set (DUNDIE_ENV_FILE overrides the path).
source "$SERVER_DIR/scripts/load-env.sh"
load_env_file "${DUNDIE_ENV_FILE:-$SERVER_DIR/.env}"
MODELS="${DUPLEX_HOME:-$SERVER_DIR/.cache/dundie-duplex}/models"
SERVER="${CARGO_TARGET_DIR:-$SERVER_DIR/target}/release/server-duplex"
CODEC="$MODELS/personaplex-7b-v1/tokenizer-e351c8d8-checkpoint125.safetensors"
VOICE="${DUPLEX_VOICE:-VARF0}"

die() { echo "ERROR: $*" >&2; exit 1; }

if [[ "$(uname)" == Darwin ]]; then
    [[ "${1:-}" != talk ]] || die "talk needs PipeWire, so it runs on Linux only. On a Mac, call from the browser."
else
    command -v nvidia-smi >/dev/null && nvidia-smi -L >/dev/null 2>&1 || die "no NVIDIA GPU found. The model server needs one."
fi
for f in "$SERVER" "$CODEC" "$MODELS/personaplex-7b-v1-q4_k-GGUF/model-q4_k.gguf" \
    "$MODELS/personaplex-7b-v1-q4_k-GGUF/voices/$VOICE.gguf" "$MODELS/moshi-common/tokenizer_spm_32k_3.model"; do
    [[ -f "$f" ]] || die "$f is missing. Run server-duplex/scripts/setup.sh first."
done

args=(--model-dir "$MODELS" --codec "$CODEC" --port "${DUPLEX_PORT:-4100}")
if [[ "${1:-}" == talk ]]; then
    shift
    TALK="$(dirname "$SERVER")/talk"
    [[ -f "$TALK" ]] || die "$TALK is missing. Run server-duplex/scripts/setup.sh first."
    exec "$TALK" "${args[@]}" --voice "$VOICE" "$@"
fi
exec "$SERVER" "${args[@]}" "$@"
