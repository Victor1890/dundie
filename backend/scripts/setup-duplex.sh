#!/usr/bin/env bash
# Build patched moshi.cpp with CUDA and download the pinned PersonaPlex model files.
# Everything goes to $DUPLEX_HOME (default: ~/.cache/dundie-duplex, shared by every worktree).
# Spec: docs/specs/personaplex-integration.md section 3.
set -euo pipefail

BACKEND_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DUPLEX_HOME="${DUPLEX_HOME:-${XDG_CACHE_HOME:-$HOME/.cache}/dundie-duplex}"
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
    got="$(sha256sum "$file" | cut -d' ' -f1)"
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
        curl -fL --retry 3 -C - "${progress[@]}" -o "$dest.part" "$url" || die "download failed: $url"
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

main() {
    check_env
    print_license_notice
    mkdir -p "$DUPLEX_HOME"
    build
    download_models
    echo "Done. moshi.cpp and models are in $DUPLEX_HOME"
}

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then main "$@"; fi
