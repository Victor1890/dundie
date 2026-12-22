#!/usr/bin/env bash
# Linux: build patched moshi.cpp with CUDA and download the pinned PersonaPlex model files.
# macOS (Darwin, Apple Silicon): set up the pinned personaplex-mlx in a Python 3.12 venv
# and download the PersonaPlex weights. Runs under /bin/bash 3.2.
# Everything goes to $DUPLEX_HOME (default: backend/duplex/.cache/dundie-duplex).
# Spec: docs/specs/personaplex-integration.md section 3.
set -euo pipefail

BACKEND_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# backend/.env fills in what the shell has not set (DUNDIE_ENV_FILE overrides the path).
source "$BACKEND_DIR/scripts/load-env.sh"
load_env_file "${DUNDIE_ENV_FILE:-$BACKEND_DIR/.env}"
DUPLEX_HOME="${DUPLEX_HOME:-$BACKEND_DIR/duplex/.cache/dundie-duplex}"
PATCH_DIR="$BACKEND_DIR/duplex/patches"
MIN_GPU_MIB=5500 # a "6 GB" card reports 6075 to 6144 MiB

# Pinned sources (full commits).
MOSHI_URL=https://github.com/Codes4Fun/moshi.cpp
MOSHI_SHA=f1fabbd14a506076d4d0a9755811598220ee9e13
GGML_URL=https://github.com/Codes4Fun/ggml # branch for_moshi
GGML_SHA=8cf09e9cd3c227ecb42aefc544c820b6c63a28f3
SPM_URL=https://github.com/google/sentencepiece # tag v0.2.0
SPM_SHA=17d7580d6407802f85855d2cc9190634e2c95624

# Pinned model files: "<repo>@<revision> <path> <sha256>".
PERSONA_REPO=Codes4Fun/personaplex-7b-v1-q4_k-GGUF
PERSONA_REV=1685c70257e525bc6c72470eee1ab2cacff3f709
COMMON_REPO=Codes4Fun/moshi-common
COMMON_REV=a39d64307b971321140a67dc1bc4a8b0e43e4e6b
MODEL_FILES=(
    "$PERSONA_REPO $PERSONA_REV model-q4_k.gguf 73c4eb247740a48eebe5319ef767669dc8a06fd333b152a6cd6e12bacb64553d"
    "$PERSONA_REPO $PERSONA_REV personaplex-config.json 1b215765f6aafc6ef2592dadefcd8ad39c8b56d6eda25242be301b4af36b986a"
    "$PERSONA_REPO $PERSONA_REV voices/VARF0.gguf 4b0f02a478a12a2a11440d8b8314ad19b6a215f5f7676754402871030041dcc9"
    "$COMMON_REPO $COMMON_REV mimi-e351c8d8-125.gguf 7e0c9ced83cbd035f70b82f1c5602673083fcccec006ea29f48d2e32c60ec697"
    "$COMMON_REPO $COMMON_REV tokenizer_spm_32k_3.model 78d4336533ddc26f9acf7250d7fb83492152196c6ea4212c841df76933f18d2d"
)

# macOS MLX path. Patches live in duplex/mlx/patches.
MLX_PATCH_DIR="$BACKEND_DIR/duplex/mlx/patches"
MLX_URL=https://github.com/Acelogic/personaplex-mlx
MLX_SHA=71a4445ddeee219f8ebc0e38bfbb9f46d73dbb2b
# HF_TOKEN is optional on both platforms (see hf_curl). Ungated mirror by default. Set PERSONAPLEX_WEIGHTS_REPO=nvidia/personaplex-7b-v1 (gated) plus HF_TOKEN for the official weights.
DEFAULT_WEIGHTS_REPO=kp-forks/personaplex-7b-v1
# Pinned weight files: "<path> <sha256>".
MLX_FILES=(
    "model.safetensors db1290db583cdaa6cb4de444ed279e0b586ca2a372b41434b07a7461c8c0e2f4"
    "tokenizer-e351c8d8-checkpoint125.safetensors 09b782f0629851a271227fb9d36db65c041790365f11bbe5d3d59369cf863f50"
    "tokenizer_spm_32k_3.model 78d4336533ddc26f9acf7250d7fb83492152196c6ea4212c841df76933f18d2d"
)

# Voice prompts: one archive, "voices/<NAME>.pt" entries, extracted to weights/voices_cpu.
VOICES_FILE=voices.tgz
VOICES_SHA=8564e9ca7a06ca723b07c3a77c623f0faa5937d04b2647b3a727b06c5ca0b7bb

die() { echo "ERROR: $*" >&2; exit 1; }

check_env() {
    command -v nvidia-smi >/dev/null || die "nvidia-smi not found. An NVIDIA GPU with a driver is required."
    local mem
    mem="$(nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits 2>/dev/null | head -n1 | tr -dc 0-9)"
    [[ -n "$mem" ]] || die "nvidia-smi found no NVIDIA GPU."
    ((mem >= MIN_GPU_MIB)) || die "GPU has $mem MiB; at least 6 GB is required."
    command -v nvcc >/dev/null || die "nvcc not found. Install the CUDA toolkit and put nvcc on PATH."
    command -v cmake >/dev/null || die "cmake not found. Install cmake."
    command -v git >/dev/null || die "git not found."
    command -v curl >/dev/null || die "curl not found."
    command -v sha256sum >/dev/null || die "sha256sum not found."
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
    else
        got="$(shasum -a 256 "$file" | cut -d' ' -f1)"
    fi
    if [[ "$got" != "$want" ]]; then
        rm -f "$file"
        echo "ERROR: checksum mismatch for $file (wanted $want, got $got). File removed." >&2
        return 1
    fi
}

# fetch_pinned <dir> <url> <sha>: shallow checkout of one exact commit.
fetch_pinned() {
    local dir=$1 url=$2 sha=$3
    if [[ ! -d "$dir/.git" ]]; then
        mkdir -p "$dir"
        git -C "$dir" init -q
        git -C "$dir" remote add origin "$url"
    fi
    git -C "$dir" cat-file -e "$sha^{commit}" 2>/dev/null || git -C "$dir" fetch -q --depth 1 origin "$sha"
    git -C "$dir" checkout -q -f "$sha"
    git -C "$dir" clean -q -fdx -e build -e install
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

build() {
    local src="$DUPLEX_HOME/src" jobs
    jobs="$(nproc 2>/dev/null || echo 4)"

    echo "== sentencepiece $SPM_SHA"
    fetch_pinned "$src/sentencepiece" "$SPM_URL" "$SPM_SHA"
    cmake -S "$src/sentencepiece" -B "$src/sentencepiece/build" -DCMAKE_BUILD_TYPE=Release \
        -DSPM_ENABLE_SHARED=OFF -DCMAKE_POSITION_INDEPENDENT_CODE=ON -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DCMAKE_CXX_FLAGS="-include cstdint" \
        -DCMAKE_INSTALL_PREFIX="$src/sentencepiece/install" >/dev/null
    cmake --build "$src/sentencepiece/build" -j "$jobs" --target install >/dev/null

    echo "== ggml $GGML_SHA (CUDA)"
    fetch_pinned "$src/ggml" "$GGML_URL" "$GGML_SHA"
    cmake -S "$src/ggml" -B "$src/ggml/build" -DCMAKE_BUILD_TYPE=Release -DGGML_CUDA=ON >/dev/null
    cmake --build "$src/ggml/build" -j "$jobs"

    echo "== moshi.cpp $MOSHI_SHA + patches"
    fetch_pinned "$src/moshi.cpp" "$MOSHI_URL" "$MOSHI_SHA"
    local patch
    for patch in "$PATCH_DIR"/*.patch; do
        echo "patch $(basename "$patch")"
        git -C "$src/moshi.cpp" apply "$patch" || die "patch failed: $patch"
    done
    cmake -S "$src/moshi.cpp" -B "$src/moshi.cpp/build" -DCMAKE_BUILD_TYPE=Release \
        -DGGML_INCLUDE_DIR="$src/ggml/include" -DGGML_LIBRARY_DIR="$src/ggml/build/src" \
        -DSentencePiece_INCLUDE_DIR="$src/sentencepiece/install/include" \
        -DSentencePiece_LIBRARY_DIR="$src/sentencepiece/install/lib" \
        -DMOSHI_BUILD_TOOLS=OFF >/dev/null
    cmake --build "$src/moshi.cpp/build" -j "$jobs"

    echo "== model server"
    cmake -S "$BACKEND_DIR/duplex/server" -B "$DUPLEX_HOME/server" -DCMAKE_BUILD_TYPE=Release \
        -DMOSHI_DIR="$src/moshi.cpp" \
        -DGGML_INCLUDE_DIR="$src/ggml/include" -DGGML_LIBRARY_DIR="$src/ggml/build/src" \
        -DSentencePiece_INCLUDE_DIR="$src/sentencepiece/install/include" \
        -DSentencePiece_LIBRARY_DIR="$src/sentencepiece/install/lib" >/dev/null
    cmake --build "$DUPLEX_HOME/server" -j "$jobs"
}

check_env_darwin() {
    [[ "$(uname -m)" == arm64 ]] || die "Apple Silicon (arm64) is required."
    command -v git >/dev/null || die "git not found."
    command -v curl >/dev/null || die "curl not found."
    command -v uv >/dev/null || die "uv not found. Install uv: https://docs.astral.sh/uv/"
    if [[ "${PERSONAPLEX_WEIGHTS_REPO:-}" == nvidia/personaplex-7b-v1 && -z "${HF_TOKEN:-}" ]]; then
        die "HF_TOKEN is not set. nvidia/personaplex-7b-v1 is gated: accept its license on Hugging Face, then export HF_TOKEN."
    fi
}

download_mlx_weights() {
    local repo="${PERSONAPLEX_WEIGHTS_REPO:-$DEFAULT_WEIGHTS_REPO}"
    local dir="$DUPLEX_HOME/mlx/weights" entry path sha dest url
    mkdir -p "$dir"
    for entry in "${MLX_FILES[@]}"; do
        read -r path sha <<<"$entry"
        dest="$dir/$path"
        if [[ -f "$dest" ]] && verify_sha256 "$dest" "$sha" 2>/dev/null; then
            echo "ok  $path (already downloaded)"
            continue
        fi
        url="https://huggingface.co/$repo/resolve/main/$path"
        echo "get $path"
        hf_curl -fL --retry 3 -C - -o "$dest.part" "$url" || die "download failed: $url"
        mv "$dest.part" "$dest"
        verify_sha256 "$dest" "$sha" || exit 1
    done
}

# download_voices: fetch voices.tgz, check it, refuse unsafe entries, then extract.
download_voices() {
    local repo="${PERSONAPLEX_WEIGHTS_REPO:-$DEFAULT_WEIGHTS_REPO}"
    local dir="$DUPLEX_HOME/mlx/weights" dest entry
    dest="$dir/$VOICES_FILE"
    if [[ -f "$dest" ]] && verify_sha256 "$dest" "$VOICES_SHA" 2>/dev/null; then
        echo "ok  $VOICES_FILE (already downloaded)"
    else
        echo "get $VOICES_FILE"
        hf_curl -fL --retry 3 -C - -o "$dest.part" "https://huggingface.co/$repo/resolve/main/$VOICES_FILE" ||
            die "download failed: $VOICES_FILE"
        mv "$dest.part" "$dest"
        verify_sha256 "$dest" "$VOICES_SHA" || exit 1
    fi
    while IFS= read -r entry; do
        case "$entry" in
        /* | .. | ../* | */.. | */../*) die "unsafe path in $VOICES_FILE: $entry" ;;
        esac
    done < <(tar -tzf "$dest" || echo "/unreadable")
    mkdir -p "$dir/voices_cpu"
    tar -xzf "$dest" -C "$dir/voices_cpu" --strip-components=1 || die "could not extract $VOICES_FILE"
}

setup_mlx() {
    local mlx="$DUPLEX_HOME/mlx" patch
    echo "== python 3.12 venv"
    uv venv --python 3.12 "$mlx/venv" || die "could not create the Python 3.12 venv."
    echo "== personaplex-mlx $MLX_SHA + patches"
    fetch_pinned "$mlx/src" "$MLX_URL" "$MLX_SHA"
    for patch in "$MLX_PATCH_DIR"/*.patch; do
        echo "patch $(basename "$patch")"
        git -C "$mlx/src" apply "$patch" || die "patch failed: $patch"
    done
    echo "== install"
    uv pip install --python "$mlx/venv/bin/python" "$mlx/src"
    echo "== weights"
    download_mlx_weights
    download_voices
}

main() {
    if [[ "$(uname)" == Darwin ]]; then
        check_env_darwin
        print_license_notice
        mkdir -p "$DUPLEX_HOME"
        setup_mlx
        echo "Done. personaplex-mlx and weights are in $DUPLEX_HOME/mlx"
        return
    fi
    check_env
    print_license_notice
    mkdir -p "$DUPLEX_HOME"
    build
    download_models
    echo "Done. moshi.cpp and models are in $DUPLEX_HOME"
}

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then main "$@"; fi
