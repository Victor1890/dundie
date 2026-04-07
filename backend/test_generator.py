import os
from pathlib import Path
import time

# os.environ["NO_TORCH_COMPILE"] = "1"

from generator import load_csm_1b_offline
from generator.schema import LMStudioPayload
import torch
import torchaudio
import datetime

device = "cuda" if torch.cuda.is_available() else "cpu"
print(f"Device: {device}")

generator = load_csm_1b_offline(
    csm_path="../models/csm-1b",
    mimi_path="../models/mimi",
    lm_studio=LMStudioPayload(
        url="http://localhost:1234",
        model="PrunaAI/gpt2-GGUF-smashed"
    ),
    device=device
)

generator.set_debug(False)

Path("outputs").mkdir(exist_ok=True)

# --- Warmup pass (torch.compile traces on first call) ---
print("\nWarmup pass (compiling kernels)...")
t0 = time.perf_counter()
generator.set_voice_style("conversational_a")
_ = generator.generate(
    prompt="Warmup.",
    speaker=0,
    context=[],
    max_audio_length_ms=1000,
)
if device == "cuda":
    torch.cuda.synchronize()
print(f"Warmup done in {time.perf_counter() - t0:.1f}s")

# --- Actual generation (should be faster now) ---
print("\nGenerating speech using conversational_a...")
t0 = time.perf_counter()
audio = generator.generate(
    prompt="Hello!, My name is CSM-1B and I'm excited to generate this speech for you.",
    speaker=0,
    context=[],
    max_audio_length_ms=10000,
)
if device == "cuda":
    torch.cuda.synchronize()
print(f"Generated in {time.perf_counter() - t0:.1f}s")

output_file = f"test_output_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}_a.wav"
output_path = os.path.join("outputs", output_file)
torchaudio.save(output_path, audio.unsqueeze(0).cpu(), generator.sample_rate)
print(f"Audio saved to {output_path}")

print("=" * 60)

print("\nSwitching to conversational_b voice style...")
generator.set_voice_style("conversational_b")

print("\nGenerating speech using conversational_b...")
t0 = time.perf_counter()
audio = generator.generate(
    prompt="Hello!, My name is CSM-1B and I'm excited to generate this speech for you.",
    speaker=0,
    context=[],
    max_audio_length_ms=10000,
)
if device == "cuda":
    torch.cuda.synchronize()
print(f"Generated in {time.perf_counter() - t0:.1f}s")

output_file = f"test_output_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}_b.wav"
output_path = os.path.join("outputs", output_file)
torchaudio.save(output_path, audio.unsqueeze(0).cpu(), generator.sample_rate)
print(f"Audio saved to {output_path}")