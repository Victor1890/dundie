#!/bin/bash
# Backend setup: a venv with uv and the Python dependencies.
# The call itself runs on the PersonaPlex model server: see server-duplex-rust/ (Linux) or duplex/ (macOS).
set -e

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$DIR"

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
if [[ "$(uname)" == Darwin ]]; then model_server=duplex; else model_server=server-duplex-rust; fi
echo "Set up the model server: cd ../$model_server && scripts/setup-duplex.sh"
