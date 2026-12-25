#!/usr/bin/env bash
# Linux part of setup.sh, which calls it: check the NVIDIA tools and build the server with CUDA.
set -euo pipefail

MIN_GPU_MIB=5500 # a "6 GB" card reports 6075 to 6144 MiB

die() { echo "ERROR: $*" >&2; exit 1; }

command -v nvidia-smi >/dev/null || die "nvidia-smi not found. An NVIDIA GPU with a driver is required."
mem="$(nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits 2>/dev/null | head -n1 | tr -dc 0-9)"
[[ -n "$mem" ]] || die "nvidia-smi found no NVIDIA GPU."
((mem >= MIN_GPU_MIB)) || die "GPU has $mem MiB; at least 6 GB is required."
command -v nvcc >/dev/null || die "nvcc not found. Install the CUDA toolkit and put nvcc on PATH."

cd "$(dirname "${BASH_SOURCE[0]}")/.."
cargo build --release --locked || die "the build failed."
