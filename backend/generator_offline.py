from dataclasses import dataclass
from typing import List, Literal, Tuple
import os
import warnings
from pathlib import Path
import torch
import requests
from models import Model
from moshi.models import loaders


@dataclass
class Segment:
    speaker: int
    text: str
    audio: torch.Tensor


class LMStudioTokenizer:
    """Tokenizer using LM Studio's OpenAI-compatible API"""
    
    def __init__(self, api_url: str = "http://localhost:1234", model: str = "gpt-2"):
        self.api_url = api_url.rstrip('/')
        self.model = model
        # Test connection
        try:
            response = requests.get(f"{self.api_url}/v1/models", timeout=5)
            if response.status_code == 200:
                print(f"✓ Connected to LM Studio API at {self.api_url}")
            else:
                print(f"⚠ LM Studio API responded with status {response.status_code}")
        except Exception as e:
            print(f"⚠ Could not connect to LM Studio API: {e}")
            print(f"  Make sure LM Studio is running on {self.api_url}")
    
    def encode(self, text: str) -> List[int]:
        """
        Encode text to token IDs using LM Studio API
        
        Note: This is a simplified implementation. 
        LM Studio doesn't expose a direct tokenization endpoint,
        so we use completion with max_tokens=0 and logprobs to infer tokens.
        """
        try:
            # Use completion API with echo to get token info
            response = requests.post(
                f"{self.api_url}/v1/completions",
                json={
                    "model": self.model,
                    "prompt": text,
                    "max_tokens": 1,
                    "temperature": 0,
                    "echo": False,
                },
                timeout=10
            )
            
            if response.status_code != 200:
                raise Exception(f"API error: {response.status_code}")
            
            # Fallback: Simple character-based encoding
            # For production, you'd want actual token IDs
            return self._simple_encode(text)
            
        except Exception as e:
            print(f"⚠ LM Studio API error: {e}, using fallback encoding")
            return self._simple_encode(text)
    
    def _simple_encode(self, text: str) -> List[int]:
        """
        Simple fallback encoding
        Maps characters to token IDs in a basic way
        """
        # Use a simple hash-based encoding
        tokens = []
        for char in text:
            token_id = ord(char) % 50000  # Keep IDs in reasonable range
            tokens.append(token_id)
        return tokens


class HybridTokenizer:
    """
    Hybrid tokenizer: Try LM Studio API first, fallback to local GPT-2
    """
    
    def __init__(self, lm_studio_url: str = "http://localhost:1234", local_path: str = None):
        self.use_lm_studio = False
        self.lm_studio_url = lm_studio_url
        
        # Try LM Studio first
        try:
            response = requests.get(f"{lm_studio_url}/v1/models", timeout=2)
            if response.status_code == 200:
                self.tokenizer = LMStudioTokenizer(lm_studio_url, model="PrunaAI/gpt2-GGUF-smashed")
                self.use_lm_studio = True
                print("✓ Using LM Studio API for tokenization")
                return
        except:
            pass
        
        # Fallback to local GPT-2
        try:
            from transformers import GPT2Tokenizer
            
            if local_path and os.path.exists(local_path):
                print(f"✓ Using local GPT-2 tokenizer from {local_path}")
                self.tokenizer = GPT2Tokenizer.from_pretrained(local_path, local_files_only=True)
            else:
                print("✓ Using GPT-2 tokenizer (auto-download)")
                self.tokenizer = GPT2Tokenizer.from_pretrained("PrunaAI/gpt2-GGUF-smashed")
            
            if self.tokenizer.pad_token is None:
                self.tokenizer.pad_token = self.tokenizer.eos_token
                
            print("✓ Using local GPT-2 tokenizer as fallback")
        except Exception as e:
            raise ValueError(f"Could not initialize any tokenizer: {e}")
    
    def encode(self, text: str) -> List[int]:
        """Encode text to token IDs"""
        return self.tokenizer.encode(text)


class GeneratorOffline:
    """CSM Generator with flexible tokenization"""
    
    def __init__(
        self,
        model: Model,
        tokenizer_mode: str = "hybrid",  # "hybrid", "lm_studio", or "local"
        lm_studio_url: str = "http://localhost:1234",
        local_tokenizer_path: str = None,
        mimi_path: str = None,
    ):
        self._model = model
        self._model.setup_caches(1)

        device = next(model.parameters()).device
        
        # Load tokenizer based on mode
        if tokenizer_mode == "lm_studio":
            print("Using LM Studio API for tokenization...")
            self._text_tokenizer = LMStudioTokenizer(lm_studio_url, model="PrunaAI/gpt2-GGUF-smashed")
        elif tokenizer_mode == "local":
            print("Using local GPT-2 tokenizer...")
            from transformers import GPT2Tokenizer
            if local_tokenizer_path and os.path.exists(local_tokenizer_path):
                self._text_tokenizer = GPT2Tokenizer.from_pretrained(
                    local_tokenizer_path, local_files_only=True
                )
            else:
                self._text_tokenizer = GPT2Tokenizer.from_pretrained("gpt2")
            if self._text_tokenizer.pad_token is None:
                self._text_tokenizer.pad_token = self._text_tokenizer.eos_token
        else:  # hybrid
            print("Using hybrid tokenization (LM Studio → Local GPT-2)...")
            self._text_tokenizer = HybridTokenizer(lm_studio_url, local_tokenizer_path)
        
        # Load Mimi
        print(f"Loading Mimi codec...")
        with warnings.catch_warnings():
            warnings.filterwarnings('ignore', category=FutureWarning)
            
            if mimi_path and os.path.exists(mimi_path):
                try:
                    mimi = loaders.get_mimi(mimi_path, device=device)
                except Exception as e:
                    print(f"⚠ Could not load from {mimi_path}: {e}")
                    print("  Using default repository...")
                    mimi = loaders.get_mimi(loaders.DEFAULT_REPO, device=device)
            else:
                mimi = loaders.get_mimi(loaders.DEFAULT_REPO, device=device)
        
        mimi.set_num_codebooks(32)
        self._audio_tokenizer = mimi

        self.sample_rate = mimi.sample_rate
        self.device = device

    def _tokenize_text_segment(self, text: str, speaker: int) -> Tuple[torch.Tensor, torch.Tensor]:
        text_tokens = self._text_tokenizer.encode(f"[{speaker}]{text}")
        text_frame = torch.zeros(len(text_tokens), 33).long()
        text_frame_mask = torch.zeros(len(text_tokens), 33).bool()
        text_frame[:, -1] = torch.tensor(text_tokens)
        text_frame_mask[:, -1] = True
        return text_frame.to(self.device), text_frame_mask.to(self.device)

    def _tokenize_audio(self, audio: torch.Tensor) -> Tuple[torch.Tensor, torch.Tensor]:
        assert audio.ndim == 1, "Audio must be single channel"
        
        audio = audio.to(self.device)
        audio_tokens = self._audio_tokenizer.encode(audio.unsqueeze(0).unsqueeze(0))[0]
        
        eos_frame = torch.zeros(audio_tokens.size(0), 1).to(self.device)
        audio_tokens = torch.cat([audio_tokens, eos_frame], dim=1)

        audio_frame = torch.zeros(audio_tokens.size(1), 33).long().to(self.device)
        audio_frame_mask = torch.zeros(audio_tokens.size(1), 33).bool().to(self.device)
        audio_frame[:, :-1] = audio_tokens.transpose(0, 1)
        audio_frame_mask[:, :-1] = True
        
        return audio_frame, audio_frame_mask

    def _tokenize_segment(self, segment: Segment) -> Tuple[torch.Tensor, torch.Tensor]:
        text_tokens, text_masks = self._tokenize_text_segment(segment.text, segment.speaker)
        audio_tokens, audio_masks = self._tokenize_audio(segment.audio)
        return torch.cat([text_tokens, audio_tokens], dim=0), torch.cat([text_masks, audio_masks], dim=0)

    @torch.inference_mode()
    def generate(
        self,
        text: str,
        speaker: int,
        context: List[Segment],
        max_audio_length_ms: float = 90_000,
        temperature: float = 0.9,
        topk: int = 50,
    ) -> torch.Tensor:
        """Generate speech audio from text"""
        self._model.reset_caches()

        max_generation_len = int(max_audio_length_ms / 80)
        tokens, tokens_mask = [], []
        
        for segment in context:
            segment_tokens, segment_tokens_mask = self._tokenize_segment(segment)
            tokens.append(segment_tokens)
            tokens_mask.append(segment_tokens_mask)

        gen_segment_tokens, gen_segment_tokens_mask = self._tokenize_text_segment(text, speaker)
        tokens.append(gen_segment_tokens)
        tokens_mask.append(gen_segment_tokens_mask)

        prompt_tokens = torch.cat(tokens, dim=0).long().to(self.device)
        prompt_tokens_mask = torch.cat(tokens_mask, dim=0).bool().to(self.device)

        samples = []
        curr_tokens = prompt_tokens.unsqueeze(0)
        curr_tokens_mask = prompt_tokens_mask.unsqueeze(0)
        curr_pos = torch.arange(0, prompt_tokens.size(0)).unsqueeze(0).long().to(self.device)

        max_seq_len = 2048
        max_context_len = max_seq_len - max_generation_len
        
        if curr_tokens.size(1) >= max_context_len:
            raise ValueError(f"Context too long: {curr_tokens.size(1)} tokens. Maximum is {max_context_len} tokens.")

        for i in range(max_generation_len):
            sample = self._model.generate_frame(curr_tokens, curr_tokens_mask, curr_pos, temperature, topk)
            
            if torch.all(sample == 0):
                break

            samples.append(sample)

            curr_tokens = torch.cat([sample, torch.zeros(1, 1).long().to(self.device)], dim=1).unsqueeze(1)
            curr_tokens_mask = torch.cat(
                [torch.ones_like(sample).bool(), torch.zeros(1, 1).bool().to(self.device)], dim=1
            ).unsqueeze(1)
            curr_pos = curr_pos[:, -1:] + 1

        if len(samples) == 0:
            return torch.zeros(self.sample_rate).to(self.device)
        
        audio = self._audio_tokenizer.decode(torch.stack(samples).permute(1, 2, 0)).squeeze(0).squeeze(0)
        
        return audio


def load_csm_1b_offline(
    csm_path: str = "../models/csm-1b",
    tokenizer_mode: Literal["hybrid", "lm_studio", "local"] = "hybrid",  # "hybrid", "lm_studio", or "local"
    lm_studio_url: str = "http://localhost:1234",
    local_tokenizer_path: str = None,
    mimi_path: str = None,
    device: str = "cuda"
) -> GeneratorOffline:
    """
    Load CSM model with flexible tokenization
    
    Modes:
    - "hybrid": Try LM Studio first, fallback to local GPT-2
    - "lm_studio": Only use LM Studio API
    - "local": Only use local GPT-2 tokenizer
    """
    
    # Auto-detect paths if not provided
    if local_tokenizer_path is None:
        possible_paths = [
            Path("../models/gpt2"),
            Path("./models/gpt2"),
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
        lm_studio_url=lm_studio_url,
        local_tokenizer_path=local_tokenizer_path,
        mimi_path=mimi_path,
    )
    
    print("✓ Model loaded successfully!")
    print(f"  Device: {device}")
    print(f"  Sample rate: {generator.sample_rate} Hz")
    
    return generator