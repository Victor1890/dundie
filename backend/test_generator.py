import os
os.environ["NO_TORCH_COMPILE"] = "1"

from generator_offline import load_csm_1b_offline
import torch
import torchaudio

device = "cuda" if torch.cuda.is_available() else "cpu"

# Tries LM Studio first, falls back to local GPT-2
generator = load_csm_1b_offline(
    csm_path="../models/csm-1b",
    tokenizer_mode="lm_studio",  # Smart mode!
    lm_studio_url="http://localhost:1234",
    device=device
)

audio = generator.generate(
    text="Hello! Using hybrid tokenization with LM Studio.",
    speaker=0,
    context=[],
    max_audio_length_ms=10000,
)

torchaudio.save("output_hybrid.wav", audio.unsqueeze(0).cpu(), generator.sample_rate)
print("✓ Generated with hybrid mode")