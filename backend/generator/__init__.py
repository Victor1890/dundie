import os
import torch
from generator.offline import GeneratorOffline
from generator.schema import LMStudioPayload
from models import Model
from pathlib import Path


def load_csm_1b_offline(
    csm_path: str = "../models/csm-1b",
    tokenizer_mode: str = "hybrid",
    lm_studio: LMStudioPayload = LMStudioPayload(
        url="http://localhost:1234",
        model="PrunaAI/gpt2-GGUF-smashed"
    ),
    local_tokenizer_path: str = None,
    mimi_path: str = None,
    device: str = "cuda"
) -> GeneratorOffline:
    """
    Load CSM model with flexible tokenization
    
    Args:
        tokenizer_mode: 
            - "hybrid": Try LM Studio, fallback to local GPT-2 (default)
            - "lm_studio": Use LM Studio API only (fails if unavailable)
            - "local": Use local GPT-2 only
        lm_studio: LM Studio API payload
        mimi_path: Path to Mimi model directory or file
    """
    
    # Auto-detect paths
    if local_tokenizer_path is None:
        possible_paths = [
            Path("../models/Llama-3.2-1B"),
            Path("./models/Llama-3.2-1B"),
        ]
        for path in possible_paths:
            if path.exists():
                local_tokenizer_path = str(path)
                break
    
    if mimi_path is None:
        possible_paths = [
            Path("../models/mimi"),
            Path("./models/mimi"),
        ]
        for path in possible_paths:
            if path.exists():
                mimi_path = str(path)
                print(f"✓ Found Mimi directory at: {path}")
                break
    
    # Load CSM model
    print(f"Loading CSM model from {csm_path}...")
    if not os.path.exists(csm_path):
        raise FileNotFoundError(f"CSM model not found at {csm_path}")
    
    model = Model.from_pretrained(csm_path, local_files_only=True)
    model.to(device=device, dtype=torch.bfloat16)
    
    # Create generator
    generator = GeneratorOffline(
        model=model,
        tokenizer_mode=tokenizer_mode,
        lm_studio=lm_studio,
        local_tokenizer_path=local_tokenizer_path,
        mimi_path=mimi_path,
        debug=True,
        enable_conversation=False
    )
    
    print("✓ Model loaded successfully!")
    print(f"  Device: {device}")
    print(f"  Sample rate: {generator.sample_rate} Hz")
    
    return generator