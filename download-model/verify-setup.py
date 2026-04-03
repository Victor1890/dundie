# verify_setup.py
import sys

print("Checking dependencies...")

try:
    import torch
    print(f"✅ PyTorch {torch.__version__}")
    print(f"   CUDA available: {torch.cuda.is_available()}")
    if torch.cuda.is_available():
        print(f"   CUDA version: {torch.version.cuda}")
        print(f"   GPU: {torch.cuda.get_device_name(0)}")
except ImportError:
    print("❌ PyTorch not installed")
    sys.exit(1)

try:
    import torchaudio
    print(f"✅ Torchaudio {torchaudio.__version__}")
except ImportError:
    print("❌ Torchaudio not installed")
    sys.exit(1)

try:
    import transformers
    print(f"✅ Transformers {transformers.__version__}")
except ImportError:
    print("❌ Transformers not installed")
    sys.exit(1)

try:
    from huggingface_hub import snapshot_download
    print(f"✅ HuggingFace Hub installed")
except ImportError:
    print("❌ HuggingFace Hub not installed")
    sys.exit(1)

try:
    import numpy
    print(f"✅ NumPy {numpy.__version__}")
except ImportError:
    print("❌ NumPy not installed")
    sys.exit(1)

try:
    import scipy
    print(f"✅ SciPy {scipy.__version__}")
except ImportError:
    print("❌ SciPy not installed")
    sys.exit(1)

# Check if CSM repo exists
import os
if os.path.exists('./csm/generator.py'):
    print("✅ CSM repository found")
else:
    print("❌ CSM repository not found")
    print("   Run: git clone https://github.com/SesameAILabs/csm.git")
    sys.exit(1)

print("\n✅ All dependencies verified! Ready to run.")