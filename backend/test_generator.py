import os

os.environ["NO_TORCH_COMPILE"] = "1"

from generator import load_csm_1b_offline
from generator.schema import LMStudioPayload
import torch
import torchaudio

device = "cuda" if torch.cuda.is_available() else "cpu"

# This will auto-download Mimi if needed
generator = load_csm_1b_offline(
    csm_path="../models/csm-1b",
    tokenizer_mode="hybrid",
    mimi_path="../models/mimi",
    lm_studio=LMStudioPayload(
        url="http://localhost:1234",
      model="PrunaAI/gpt2-GGUF-smashed"  
    ),
    device=device
)

text, audio = generator.chat_and_speak(
    user_message="Hello! Testing the chat and speak function.",
    speaker=0,
    system_prompt="You are a helpful assistant that responds to user messages with text and speech."
)

print(f"Generated text: {text}")

torchaudio.save("outputs/test_output.wav", audio.unsqueeze(0).cpu(), generator.sample_rate)
print("✓ Audio saved to outputs/test_output.wav")

# print("\nGenerating speech...")
# audio = generator.generate(
#     prompt="Hello! Testing the fixed Mimi loader.",
#     speaker=0,
#     context=[],
#     max_audio_length_ms=10000,
# )

# torchaudio.save("outputs/test_output.wav", audio.unsqueeze(0).cpu(), generator.sample_rate)
# print("✓ Audio saved to outputs/test_output.wav")