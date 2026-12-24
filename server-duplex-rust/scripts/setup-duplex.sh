#!/usr/bin/env bash
# Build the Rust model server with CUDA and download the pinned PersonaPlex model files.
# The build goes to target/, the models to $DUPLEX_HOME (default: .cache/dundie-duplex).
# Spec: docs/specs/personaplex-integration.md section 3.
set -euo pipefail

SERVER_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# .env fills in what the shell has not set (DUNDIE_ENV_FILE overrides the path).
source "$SERVER_DIR/scripts/load-env.sh"
load_env_file "${DUNDIE_ENV_FILE:-$SERVER_DIR/.env}"
DUPLEX_HOME="${DUPLEX_HOME:-$SERVER_DIR/.cache/dundie-duplex}"
MIN_GPU_MIB=5500 # a "6 GB" card reports 6075 to 6144 MiB

# Pinned model files: "<repo> <revision> <path> <sha256>".
PERSONA="Codes4Fun/personaplex-7b-v1-q4_k-GGUF 1685c70257e525bc6c72470eee1ab2cacff3f709"
COMMON="Codes4Fun/moshi-common a39d64307b971321140a67dc1bc4a8b0e43e4e6b"
CODEC="kp-forks/personaplex-7b-v1 be1404e0a38a72889cacd7c3908e63aa5bebcaae"
MODEL_FILES=(
    "$PERSONA model-q4_k.gguf 73c4eb247740a48eebe5319ef767669dc8a06fd333b152a6cd6e12bacb64553d"
    "$PERSONA voices/VARF0.gguf 4b0f02a478a12a2a11440d8b8314ad19b6a215f5f7676754402871030041dcc9"
    "$COMMON tokenizer_spm_32k_3.model 78d4336533ddc26f9acf7250d7fb83492152196c6ea4212c841df76933f18d2d"
    "$CODEC tokenizer-e351c8d8-checkpoint125.safetensors 09b782f0629851a271227fb9d36db65c041790365f11bbe5d3d59369cf863f50"
)

die() { echo "ERROR: $*" >&2; exit 1; }

check_env() {
    [[ "$(uname)" == Linux ]] || die "this server needs Linux. On a Mac run duplex/scripts/setup-duplex.sh."
    command -v nvidia-smi >/dev/null || die "nvidia-smi not found. An NVIDIA GPU with a driver is required."
    local mem tool
    mem="$(nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits 2>/dev/null | head -n1 | tr -dc 0-9)"
    [[ -n "$mem" ]] || die "nvidia-smi found no NVIDIA GPU."
    ((mem >= MIN_GPU_MIB)) || die "GPU has $mem MiB; at least 6 GB is required."
    command -v nvcc >/dev/null || die "nvcc not found. Install the CUDA toolkit and put nvcc on PATH."
    command -v cargo >/dev/null || die "cargo not found. Install Rust: https://rustup.rs"
    for tool in curl sha256sum; do
        command -v "$tool" >/dev/null || die "$tool not found."
    done
}

print_license_notice() {
    cat <<'NOTICE'
================================================================
PersonaPlex model weights are licensed under the NVIDIA Open Model License:
  https://www.nvidia.com/en-us/agreements/enterprise-software/nvidia-open-model-license/
This script downloads them from Hugging Face for your own use.
This repository does not redistribute the weights.
================================================================
NOTICE
}

# verify_sha256 <file> <expected>; deletes the file on mismatch.
verify_sha256() {
    local file=$1 want=$2 got
    got="$(sha256sum "$file" | cut -d' ' -f1)"
    if [[ "$got" != "$want" ]]; then
        rm -f "$file"
        echo "ERROR: checksum mismatch for $file (wanted $want, got $got). File removed." >&2
        return 1
    fi
}

# hf_curl <curl args>: the token goes through stdin, so it never shows in ps.
hf_curl() {
    if [[ -n "${HF_TOKEN:-}" ]]; then
        printf 'header = "Authorization: Bearer %s"\n' "$HF_TOKEN" | curl -K - "$@"
    else
        curl "$@"
    fi
}

download_models() {
    local entry repo rev path sha dest url progress=()
    [[ -t 2 ]] || progress=(--no-progress-meter)
    for entry in "${MODEL_FILES[@]}"; do
        read -r repo rev path sha <<<"$entry"
        dest="$DUPLEX_HOME/models/${repo#*/}/$path"
        if [[ -f "$dest" ]] && verify_sha256 "$dest" "$sha" 2>/dev/null; then
            echo "ok  $path (already downloaded)"
            continue
        fi
        mkdir -p "$(dirname "$dest")"
        url="https://huggingface.co/$repo/resolve/$rev/$path"
        echo "get $path"
        hf_curl -fL --retry 3 -C - "${progress[@]}" -o "$dest.part" "$url" || die "download failed: $url"
        mv "$dest.part" "$dest"
        verify_sha256 "$dest" "$sha" || exit 1
    done
}

main() {
    check_env
    print_license_notice
    echo "== model server"
    (cd "$SERVER_DIR" && cargo build --release --locked) || die "the build failed."
    download_models
    echo "Done. Models are in $DUPLEX_HOME/models. Start the server with scripts/run-duplex.sh"
}

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then main "$@"; fi
