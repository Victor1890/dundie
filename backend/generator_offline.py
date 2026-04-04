from dataclasses import dataclass
from typing import List, Tuple
import os
import torch
from models import Model
from moshi.models import loaders  # This handles Mimi correctly
from transformers import AutoTokenizer
from tokenizers.processors import TemplateProcessing

@dataclass
class Segment:
    speaker: int
    text: str
    audio: torch.Tensor

def load_llama3_tokenizer_local(local_path: str):
    """Load Llama tokenizer from local path"""
    tokenizer = AutoTokenizer.from_pretrained(local_path, local_files_only=True)
    bos = tokenizer.bos_token
    eos = tokenizer.eos_token
    tokenizer._tokenizer.post_processor = TemplateProcessing(
        single=f"{bos}:0 $A:0 {eos}:0",
        pair=f"{bos}:0 $A:0 {eos}:0 {bos}:1 $B:1 {eos}:1",
        special_tokens=[(f"{bos}", tokenizer.bos_token_id), (f"{eos}", tokenizer.eos_token_id)],
    )
    return tokenizer


class GeneratorOffline:
    """CSM Generator that works offline"""
    
    def __init__(
        self,
        model: Model,
        tokenizer_path: str,
    ):
        self._model = model
        self._model.setup_caches(1)

        # Load tokenizer
        self._text_tokenizer = load_llama3_tokenizer_local(tokenizer_path)

        device = next(model.parameters()).device
        
        # Load Mimi using moshi's loader (downloads automatically if needed)
        print(f"Loading Mimi codec using moshi loader...")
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
    csm_path: str,
    llama_tokenizer_path: str = None,
    device: str = "cuda"
) -> GeneratorOffline:
    """
    Load CSM model from local files
    Mimi will be downloaded automatically by moshi package
    """
    from pathlib import Path
    
    # Auto-detect tokenizer
    if llama_tokenizer_path is None:
        possible_paths = [
            # Path.home() / ".cache/lm-studio/models/meta-llama/Llama-3.2-1B",
            # Path.home() / ".cache/lm-studio/models/lmstudio-community/Meta-Llama-3.2-1B-Instruct-GGUF",
            Path("../download-model/models/smol_llama-220M-openhermes-GGUF"),
        ]
        
        for path in possible_paths:
            if path.exists():
                llama_tokenizer_path = str(path)
                print(f"✓ Auto-detected tokenizer at: {path}")
                break
        
        if llama_tokenizer_path is None:
            raise FileNotFoundError(
                "Could not find Llama-3.2-1B tokenizer. Please specify llama_tokenizer_path",
                Path.home()
            )
    
    # Load CSM model
    print(f"Loading CSM model from {csm_path}...")
    if not os.path.exists(csm_path):
        raise FileNotFoundError(f"CSM model not found at {csm_path}")
    
    model = Model.from_pretrained(csm_path, local_files_only=True)
    model.to(device=device, dtype=torch.bfloat16)
    
    # Create generator (Mimi handled internally)
    generator = GeneratorOffline(
        model=model,
        tokenizer_path=llama_tokenizer_path,
    )
    
    print("✓ Model loaded successfully!")
    print(f"  Device: {device}")
    print(f"  Sample rate: {generator.sample_rate} Hz")
    
    return generator