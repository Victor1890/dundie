#!/usr/bin/env bash
# macOS (Apple Silicon): set up the pinned personaplex-mlx in a Python 3.12 venv
# and download the PersonaPlex weights. Runs under /bin/bash 3.2.
# Linux uses server-duplex-rust/scripts/setup-duplex.sh instead.
# Everything goes to $DUPLEX_HOME (default: duplex/.cache/dundie-duplex),
# except the venv: $DUPLEX_MLX_VENV (default: duplex/venv).
# Spec: docs/specs/personaplex-integration.md section 3.
set -euo pipefail

DUPLEX_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# duplex/.env fills in what the shell has not set (DUNDIE_ENV_FILE overrides the path).
source "$DUPLEX_DIR/scripts/load-env.sh"
load_env_file "${DUNDIE_ENV_FILE:-$DUPLEX_DIR/.env}"
DUPLEX_HOME="${DUPLEX_HOME:-$DUPLEX_DIR/.cache/dundie-duplex}"
MLX_VENV="${DUPLEX_MLX_VENV:-$DUPLEX_DIR/venv}"

# Pinned source (full commit). Patches live in duplex/mlx/patches.
MLX_PATCH_DIR="$DUPLEX_DIR/mlx/patches"
MLX_URL=https://github.com/Acelogic/personaplex-mlx
MLX_SHA=71a4445ddeee219f8ebc0e38bfbb9f46d73dbb2b
# The weights come from this ungated mirror. HF_TOKEN is optional (see hf_curl).
MLX_WEIGHTS_REPO=kp-forks/personaplex-7b-v1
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

check_env() {
    [[ "$(uname)" == Darwin ]] || die "this server needs macOS. On Linux run server-duplex-rust/scripts/setup-duplex.sh."
    [[ "$(uname -m)" == arm64 ]] || die "Apple Silicon (arm64) is required."
    command -v git >/dev/null || die "git not found."
    command -v curl >/dev/null || die "curl not found."
    command -v uv >/dev/null || die "uv not found. Install uv: https://docs.astral.sh/uv/"
}

download_mlx_weights() {
    local repo="$MLX_WEIGHTS_REPO"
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
    local repo="$MLX_WEIGHTS_REPO"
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
    uv venv --clear --python 3.12 "$MLX_VENV" || die "could not create the Python 3.12 venv."
    echo "== personaplex-mlx $MLX_SHA + patches"
    fetch_pinned "$mlx/src" "$MLX_URL" "$MLX_SHA"
    for patch in "$MLX_PATCH_DIR"/*.patch; do
        echo "patch $(basename "$patch")"
        git -C "$mlx/src" apply "$patch" || die "patch failed: $patch"
    done
    echo "== install"
    uv pip install --python "$MLX_VENV/bin/python" "$mlx/src"
    echo "== weights"
    download_mlx_weights
    download_voices
}

main() {
    check_env
    print_license_notice
    mkdir -p "$DUPLEX_HOME"
    setup_mlx
    echo "Done. personaplex-mlx and weights are in $DUPLEX_HOME/mlx"
}

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then main "$@"; fi
