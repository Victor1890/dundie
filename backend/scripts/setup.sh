#!/bin/bash
# Backend setup: a venv with uv and the Python dependencies.
# The call itself runs on the PersonaPlex model server: see setup-duplex.sh.
set -e

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$DIR"

# backend/.env fills in what the shell has not set (DUNDIE_ENV_FILE overrides the path).
source "$DIR/scripts/load-env.sh"
load_env_file "${DUNDIE_ENV_FILE:-$DIR/.env}"

echo "=== Dundie Backend Setup ==="

if ! command -v uv &>/dev/null; then
    echo "ERROR: uv not found."
    echo "Install: https://docs.astral.sh/uv/getting-started/installation/"
    exit 1
fi

if [ -f "$DIR/.venv/bin/python" ]; then
    echo "Venv already exists, skipping install. Delete .venv to force reinstall."
else
    uv venv .venv --python 3.10
    uv pip install -e ".[dev]" --python .venv/bin/python
fi

echo ""
echo "=== Setup complete ==="
echo "Activate the venv: source .venv/bin/activate"
echo "Set up the model server: scripts/setup-duplex.sh"
