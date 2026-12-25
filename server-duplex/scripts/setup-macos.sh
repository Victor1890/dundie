#!/usr/bin/env bash
# macOS part of setup.sh, which calls it: check the Mac and build the server with Metal.
# Runs under /bin/bash 3.2.
set -euo pipefail

die() { echo "ERROR: $*" >&2; exit 1; }

[[ "$(uname -m)" == arm64 ]] || die "Apple Silicon (arm64) is required."

cd "$(dirname "${BASH_SOURCE[0]}")/.."
cargo build --release --locked --no-default-features --features metal || die "the build failed."
