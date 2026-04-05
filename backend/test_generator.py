import os
os.environ["NO_TORCH_COMPILE"] = "1"

from generator_offline import load_csm_1b_offline
import torch
import torchaudio

device = "cuda" if torch.cuda.is_available() else "cpu"

# This will auto-download Mimi if needed
generator = load_csm_1b_offline(
    csm_path="../models/csm-1b",
    tokenizer_mode="hybrid",
    mimi_path="../models/mimi",
    lm_studio_url="http://localhost:1234",
    device=device
)

print("\nGenerating speech...")
audio = generator.generate(
    text="Hello! Testing the fixed Mimi loader.",
    speaker=0,
    context=[],
    max_audio_length_ms=10000,
)

torchaudio.save("outputs/test_output.wav", audio.unsqueeze(0).cpu(), generator.sample_rate)
print("✓ Audio saved to outputs/test_output.wav")