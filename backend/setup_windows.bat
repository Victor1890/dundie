@echo off
setlocal enabledelayedexpansion
REM Setup script for dundie-v1 backend (Windows)
REM Creates a venv with uv, installs deps, verifies CUDA

set "DIR=%~dp0"
cd /d "%DIR%"
set UV_LINK_MODE=copy

echo === Dundie Backend Setup ===

REM 1. Check for uv
where uv >nul 2>&1
if %errorlevel% neq 0 (
    echo ERROR: uv not found.
    echo   Install: https://docs.astral.sh/uv/getting-started/installation/
    pause
    exit /b 1
)

REM 2. Check Python is available via uv
where python >nul 2>&1
if %errorlevel% neq 0 (
    echo ERROR: Python not found. install it or uv: https://docs.astral.sh/uv/getting-started/installation/
    pause
    exit /b 1
)

REM 3. Create venv + install deps (skip if already exists)
if exist ".venv\Scripts\python.exe" (
    echo Venv already exists, skipping install. Delete .venv to force reinstall.
) else (
    echo Creating venv and installing dependencies...
    uv venv .venv --python 3.10

    REM 4. Detect CUDA and install torch with GPU support if available
    echo.
    echo Checking for NVIDIA GPU...
    nvidia-smi >nul 2>&1
    if !errorlevel! equ 0 (
        echo NVIDIA GPU detected, installing PyTorch with CUDA 12.8 support...
        uv pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu128 --python .venv\Scripts\python.exe
    ) else (
        echo No NVIDIA GPU detected, using CPU-only PyTorch.
        uv pip install torch torchvision torchaudio --python .venv\Scripts\python.exe
    )

    REM 5. Install remaining dependencies
    echo Installing remaining dependencies...
    uv pip install numpy==1.26.4 fastapi==0.136.1 uvicorn==0.47.0 httpx==0.28.1 faster-whisper==1.2.1 qwen-tts==0.1.1 "faster-qwen3-tts>=0.2.6" "transformers>=4.57" librosa==0.11.0 soundfile==0.14.0 --python .venv\Scripts\python.exe
)

REM 6. Verify CUDA
echo.
.venv\Scripts\python.exe -c "import torch; assert torch.cuda.is_available(), 'CUDA not available'; print(f'PyTorch {torch.__version__}, CUDA {torch.version.cuda}, GPU: {torch.cuda.get_device_name(0)}')" || (
    echo.
    echo WARNING: CUDA not available. You may need to install a CUDA-enabled PyTorch wheel.
    echo   uv pip install torch --index-url https://download.pytorch.org/whl/cu128 --python .venv\Scripts\python.exe
    echo   Note: RTX 50xx / Blackwell GPUs need CUDA 12.8 wheels (PyTorch 2.7+).
)

echo.
echo === Setup complete ===
echo Activate: .venv\Scripts\activate
echo Run:      uv run uvicorn main:app --reload
echo.
pause
