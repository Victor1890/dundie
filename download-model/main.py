from dotenv import load_env_file
from huggingface_hub import snapshot_download
import os

load_env_file(".env")

# STEP 1: Set your token (get from https://huggingface.co/settings/tokens)
HF_TOKEN = os.getenv("HF_TOKEN")
if not HF_TOKEN:
    raise ValueError("HF_TOKEN is missing in .env")

# STEP 2: Download models (one-time, ~5GB)
print("Downloading models...")
csm_path = snapshot_download(
    repo_id="sesame/csm-1b",
    token=HF_TOKEN,
    cache_dir="./models"  # Cache directory for models
)
print(f"CSM downloaded to: {csm_path}")

# STEP 3: Use CSM
import sys
sys.path.append('./csm')  # Path to cloned CSM repo

from transformers import AutoModelForCausalLM
from generator import load_csm_1b

# Load from local cache
os.environ['TRANSFORMERS_OFFLINE'] = '1'  # Use offline mode
csm = load_csm_1b(device="cuda")

# Generate speech
audio = csm.generate(
    text="Hello, this is a test.",
    speaker=0,
    context=[],
    max_audio_length_ms=10_000
)

print("Audio generated successfully!")