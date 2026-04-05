import os
from pathlib import Path

os.environ["NO_TORCH_COMPILE"] = "1"

from generator import load_csm_1b_offline
from generator.schema import LMStudioPayload
import torch
import torchaudio
import datetime

device = "cuda" if torch.cuda.is_available() else "cpu"

# This will auto-download Mimi if needed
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

generator.set_voice_style("conversational_a")

print("\nGenerating speech using conversational_a...")
audio = generator.generate(
    prompt="Hello! Testing CSM-1B and I'm using the conversational_a voice style.",
    speaker=0,
    context=[],
    max_audio_length_ms=10000,
)

output_file = f"test_output_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}_a.wav"
output_path = os.path.join("outputs", output_file)

torchaudio.save(output_path, audio.unsqueeze(0).cpu(), generator.sample_rate)
print(f"✓ Audio saved to {output_path}")

print("=" * 60)

print("\nSwitching to conversational_b voice style...")

generator.set_voice_style("conversational_b")

print("\nGenerating speech using conversational_b...")
audio = generator.generate(
    prompt="Hello! Testing CSM-1B and I'm using the conversational_b voice style.",
    speaker=0,
    context=[],
    max_audio_length_ms=10000,
)

output_file = f"test_output_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}_b.wav"
output_path = os.path.join("outputs", output_file)

torchaudio.save(output_path, audio.unsqueeze(0).cpu(), generator.sample_rate)
print(f"✓ Audio saved to {output_path}")