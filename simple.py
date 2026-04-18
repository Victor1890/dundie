import os
os.environ["NO_TORCH_COMPILE"] = "1"


from generator import load_csm_1b
import torchaudio, torch

print({
    "cuda": torch.cuda.is_available(),
    "mps": torch.backends.mps.is_available(),
    "cpu": True,
})

device = "cpu"
if torch.cuda.is_available():
    device = "cuda"
elif torch.backends.mps.is_available():
    device = "mps"

generator = load_csm_1b(device=device, models_dir="./models")

audio = generator.generate(
    text="Hello from Sesame.",
    speaker=0,
    context=[],
    max_audio_length_ms=10_000,
)

print(f"Generated audio shape: {audio.shape}, dtype: {audio.dtype}")
torchaudio.save("audio.wav", audio.unsqueeze(0).cpu(), generator.sample_rate)