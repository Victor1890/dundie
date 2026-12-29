#!/usr/bin/env bash
# Build the Rust model server (CUDA on Linux, Metal on macOS) and download the pinned PersonaPlex model files.
#   setup.sh          build and download
#   setup.sh models   download only; needs no GPU, cargo or nvcc (used by compose.yaml)
# The build goes to target/, the models to $DUPLEX_HOME (default: .cache).
# Spec: docs/specs/personaplex-integration.md section 3. Runs under macOS's /bin/bash 3.2.
set -euo pipefail

SERVER_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# .env fills in what the shell has not set (DUNDIE_ENV_FILE overrides the path).
source "$SERVER_DIR/scripts/load-env.sh"
load_env_file "${DUNDIE_ENV_FILE:-$SERVER_DIR/.env}"
DUPLEX_HOME="${DUPLEX_HOME:-$SERVER_DIR/.cache}"

# Pinned model files: "<repo> <revision> <path> <sha256>".
PERSONA="Codes4Fun/personaplex-7b-v1-q4_k-GGUF 1685c70257e525bc6c72470eee1ab2cacff3f709"
COMMON="Codes4Fun/moshi-common a39d64307b971321140a67dc1bc4a8b0e43e4e6b"
CODEC="kyutai/mimi 89091b3e466eb6a9d11e537bf26b144f194978f7"
MODEL_FILES=(
    "$PERSONA model-q4_k.gguf 73c4eb247740a48eebe5319ef767669dc8a06fd333b152a6cd6e12bacb64553d"
    "$PERSONA voices/VARF0.gguf 4b0f02a478a12a2a11440d8b8314ad19b6a215f5f7676754402871030041dcc9"
    "$COMMON tokenizer_spm_32k_3.model 78d4336533ddc26f9acf7250d7fb83492152196c6ea4212c841df76933f18d2d"
    "$CODEC model.safetensors bac7e85083dcded655d24eaadde7e6eea34c0da1b35fa2d284e641bd2b942a5e"
)

MIN_GPU_MIB=5500 # a "6 GB" card reports 6075 to 6144 MiB
BUILD=(cargo build --release --locked)

die() { echo "ERROR: $*" >&2; exit 1; }

check_tools() {
    command -v cargo >/dev/null || die "cargo not found. Install Rust: https://rustup.rs"
    command -v curl >/dev/null || die "curl not found."
    command -v sha256sum >/dev/null || command -v shasum >/dev/null || die "sha256sum not found."
}

check_linux() {
    local mem
    command -v nvidia-smi >/dev/null || die "nvidia-smi not found. An NVIDIA GPU with a driver is required."
    # A failing nvidia-smi leaves mem empty; the next line reports it.
    mem="$(nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits 2>/dev/null | head -n1 | tr -dc 0-9)" || true
    [[ -n "$mem" ]] || die "nvidia-smi found no NVIDIA GPU."
    ((mem >= MIN_GPU_MIB)) || die "GPU has $mem MiB; at least 6 GB is required."
    command -v nvcc >/dev/null || die "nvcc not found. Install the CUDA toolkit and put nvcc on PATH."
}

check_macos() {
    [[ "$(uname -m)" == arm64 ]] || die "Apple Silicon (arm64) is required."
}

# check_platform: check the GPU and pick the build flags.
check_platform() {
    case "$(uname)" in
    Linux) check_linux ;;
    Darwin)
        check_macos
        BUILD+=(--no-default-features --features metal)
        ;;
    *) die "this server needs Linux or macOS." ;;
    esac
}

# From the server's folder, where Cargo finds .cargo/config.toml.
build_server() {
    (cd "$SERVER_DIR" && "${BUILD[@]}") || die "the build failed."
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
    if command -v sha256sum >/dev/null; then
        got="$(sha256sum "$file" | cut -d' ' -f1)"
    else # older macOS
        got="$(shasum -a 256 "$file" | cut -d' ' -f1)"
    fi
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
        hf_curl -fL --retry 3 -C - ${progress[@]+"${progress[@]}"} -o "$dest.part" "$url" || die "download failed: $url"
        mv "$dest.part" "$dest"
        verify_sha256 "$dest" "$sha" || exit 1
    done
}

main() {
    if [[ "${1:-}" == models ]]; then
        print_license_notice
        download_models
        return
    fi
    check_tools
    check_platform
    print_license_notice
    echo "== model server"
    build_server
    download_models
    echo "Done. Models are in $DUPLEX_HOME/models. Start the server with scripts/start.sh"
}

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then main "$@"; fi
