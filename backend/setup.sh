#!/bin/bash
echo "Setup script for dundie-v1 backend"
echo "Creates a venv with uv, installs deps, verify CUDA"
set -e

DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$DIR"

echo "=== Dundie Backend Setup ==="

echo ""
echo "1. Check for uv"
if ! command -v uv &>/dev/null; then
    echo "ERROR: uv not found."
    echo   "Install: https://docs.astral.sh/uv/getting-started/installation/"
    exit 1
fi

echo ""
echo "2. Create venv + install deps (skip if venv already exists)"
if [ -f "$DIR/.venv/bin/python" ]; then
    echo "Venv already exists, skipping install. Delete .venv to force reinstall."
else
    echo "Creating venv and installing dependencies..."
    uv venv .venv --python 3.10
    uv pip install -e . --python .venv/bin/python

    echo "3. Detect CUDA and install torch with GPU support if available"
    echo "Checking for NVIDIA GPU..."

    if command nvidia-smi &>/dev/null; then
        echo "NVIDIA GPU detected, installing PyTorch with CUDA 12.8 support..."
        uv pip install torch==2.5.1 torchvision torchaudio==2.5.1 --index-url https://download.pytorch.org/whl/cu128 --python .venv/bin/python
    else
        echo "No NVIDIA GPU detected, using CPU-only or MPS PyTorch."
        uv pip install torch==2.5.1 torchvision torchaudio==2.5.1 --python .venv/bin/python
    fi

    echo "4. Install remaining dependencies"
    echo "Installing remaining dependencies..."
    uv pip install numpy==1.26.4 fastapi==0.136.1 uvicorn==0.47.0 httpx==0.28.1 faster-whisper==1.2.1 qwen-tts==0.1.1 "faster-qwen3-tts>=0.2.6" "transformers>=4.57" librosa==0.11.0 soundfile==0.14.0 --python .venv/bin/python
fi

echo ""
echo "5. Verify CUDA"
.venv/bin/python -c "import torch; assert torch.cuda.is_available(), 'CUDA not available'; print(f'PyTorch {torch.__version__}, CUDA {torch.version.cuda}, GPU: {torch.cuda.get_device_name(0)}')" || {
    echo ""
    echo "WARNING: CUDA not available — usually a driver/toolkit mismatch."
    echo "  The default 'pip install' pulls the latest PyTorch wheel, built against a recent CUDA"
    echo "  toolkit. If your NVIDIA driver is older than that toolkit you'll see"
    echo "  'CUDA initialization: The NVIDIA driver on your system is too old'."
    echo "  Check your driver's max CUDA version with: nvidia-smi  (top-right 'CUDA Version')."
    echo "  Then install a matching PyTorch wheel, e.g.:"
    echo "    - Driver CUDA 12.4 (e.g. T4 / A10G / many cloud & Colab GPUs):"
    echo "        uv pip install torch==2.5.1 torchaudio==2.5.1 --index-url https://download.pytorch.org/whl/cu124 --python .venv/bin/python"
    echo "    - Driver CUDA 12.8+ (RTX 50xx / Blackwell):"
    echo "        uv pip install torch --index-url https://download.pytorch.org/whl/cu128 --python .venv/bin/python"
}

echo ""
echo "6. Check if HF_TOKEN is installed..."
if [ -z "$HF_TOKEN" ]; then
    echo "  HF_TOKEN not set. Some gated models may fail to download."
    echo "  Set it with: export HF_TOKEN=your_token_here"
else
    echo "  HF_TOKEN found."
fi


echo "7. Pre-downloading models..."
.venv/bin/python -c "
import os
from huggingface_hub import login, snapshot_download
import torch

token = os.environ.get('HF_TOKEN')
if token:
    login(token=token)

# HuggingFace models (TTS + STT)
hf_models = [
    'Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice',     # TTS
    'Systran/faster-whisper-base',              # STT
]

for model in hf_models:
    print(f'    {model}: downloading...')
    snapshot_download(model)
    print(f'    {model}: done')

# PyTorch Hub model (VAD)

print('    snakers4/silero-vad: downloading...')
torch.hub.load(repo_or_dir='snakers4/silero-vad', model='silero_vad', force_reload=False, onnx=False)
print('    snakers4/silero-vad: done')

"

echo ""
echo "=== Setup complete ==="
echo "Activate the venv: source .venv/bin/activate"