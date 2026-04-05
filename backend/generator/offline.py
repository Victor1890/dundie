import os
from pathlib import Path
from typing import List, Literal, Optional
import warnings

from torch import Tuple
import torch
from generator.chat import LMStudioConversation
from generator.schema import LMStudioPayload, Segment
from generator.tokenizer import HybridTokenizer, LMStudioTokenizer
from models import Model
from moshi.models import loaders

class GeneratorOffline:
    """CSM Generator with flexible tokenization"""
    
    def __init__(
        self,
        model: Model,
        tokenizer_mode: Literal["lm_studio", "local", "hybrid"] = "lm_studio",
        lm_studio: LMStudioPayload = LMStudioPayload(
            url="http://localhost:1234",
            model="PrunaAI/gpt2-GGUF-smashed"
        ),
        local_tokenizer_path: str = None,
        mimi_path: str = None,
    ):
        self._model = model
        self._model.setup_caches(1)

        device = next(model.parameters()).device
        
        # Load tokenizer based on mode
        print(f"Tokenizer mode: {tokenizer_mode}")
        
        if tokenizer_mode == "lm_studio":
            # LM Studio only (will fail if not available)
            print("Using LM Studio API for tokenization...")
            self._text_tokenizer = LMStudioTokenizer(lm_studio.url)
            
        elif tokenizer_mode == "local":
            # Local GPT-2 only
            print("Using local GPT-2 tokenizer...")
            from transformers import GPT2Tokenizer
            
            if local_tokenizer_path and os.path.exists(local_tokenizer_path):
                self._text_tokenizer = GPT2Tokenizer.from_pretrained(
                    local_tokenizer_path, local_files_only=True
                )
            else:
                self._text_tokenizer = GPT2Tokenizer.from_pretrained(lm_studio.model)
            
            if self._text_tokenizer.pad_token is None:
                self._text_tokenizer.pad_token = self._text_tokenizer.eos_token
                
        else:  # hybrid (default)
            # Try LM Studio, fallback to local
            print("Using hybrid tokenization (LM Studio → Local GPT-2)...")
            self._text_tokenizer = HybridTokenizer(lm_studio.url, local_tokenizer_path, lm_studio.model)
        
        # Initialize conversation engine if enable
        try:
            self.conversation = LMStudioConversation(api_url=lm_studio.url, model=lm_studio.model)
        except Exception as e:
            print(f"⚠ LM Studio conversation engine not available: {e}")
            self.conversation = None
        
        # Load Mimi
        print(f"Loading Mimi codec...")
        with warnings.catch_warnings():
            warnings.filterwarnings('ignore', category=FutureWarning)
            mimi_path_safetensors = Path(mimi_path) / "model.safetensors"
            mimi = loaders.get_mimi(str(mimi_path_safetensors), device=device)
            
        mimi.set_num_codebooks(32)
        self._audio_tokenizer = mimi

        self.sample_rate = mimi.sample_rate
        self.device = device

    def _tokenize_text_segment(self, prompt: str, speaker: int) -> Tuple[torch.Tensor, torch.Tensor]:
        text_with_speaker = f"[{speaker}]{prompt}"
        text_tokens = self._text_tokenizer.encode(text_with_speaker)
        
        print(f"  📝 Tokenized text: '{prompt}' → {len(text_tokens)} tokens")
        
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

    def chat_and_speak(
        self,
        user_message: str,
        speaker: int = 0,
        system_prompt: Optional[str] = None,
        context: List[Segment] = None,
        **generation_kwargs
    ) -> Tuple[str, torch.Tensor]:
        """
        Have a conversation with LM Studio and generate speech
        
        Returns:
            (response_text, audio_tensor)
        """

        # Get text response from LM Studio
        print(f"\n💬 User: {user_message}")
        response_text = self.conversation.chat(user_message, system_prompt)
        print(f"🤖 Assistant: {response_text}")
        
        # Generate speech for the response
        print(f"\n🎤 Generating speech...")
        audio = self.generate(
            prompt=response_text,
            speaker=speaker,
            context=context or [],
            **generation_kwargs
        )
        
        # Verify audio was generated
        if audio is not None and len(audio) > 0:
            duration_sec = len(audio) / self.sample_rate
            print(f"✓ Generated {duration_sec:.2f}s of audio ({len(audio)} samples)")
        else:
            print("⚠ Warning: No audio generated!")
        
        return response_text, audio

    @torch.inference_mode()
    def generate(
        self,
        prompt: str,
        speaker: int,
        context: List[Segment],
        max_audio_length_ms: float = 90_000,
        temperature: float = 0.9,
        topk: int = 50,
    ) -> torch.Tensor:
        """Generate speech audio from text"""
        
        print(f"\n🔊 Starting speech generation...")
        print(f"  Input text: '{prompt}'")
        print(f"  Speaker: {speaker}")
        print(f"  Max length: {max_audio_length_ms}ms")
        
        self._model.reset_caches()

        max_generation_len = int(max_audio_length_ms / 80)
        tokens, tokens_mask = [], []
        
        # Process context
        if context:
            print(f"  Processing {len(context)} context segments...")
        for segment in context:
            segment_tokens, segment_tokens_mask = self._tokenize_segment(segment)
            tokens.append(segment_tokens)
            tokens_mask.append(segment_tokens_mask)

        # Tokenize current text
        gen_segment_tokens, gen_segment_tokens_mask = self._tokenize_text_segment(prompt, speaker)
        tokens.append(gen_segment_tokens)
        tokens_mask.append(gen_segment_tokens_mask)

        prompt_tokens = torch.cat(tokens, dim=0).long().to(self.device)
        prompt_tokens_mask = torch.cat(tokens_mask, dim=0).bool().to(self.device)

        print(f"  Total tokens: {prompt_tokens.shape[0]}")

        samples = []
        curr_tokens = prompt_tokens.unsqueeze(0)
        curr_tokens_mask = prompt_tokens_mask.unsqueeze(0)
        curr_pos = torch.arange(0, prompt_tokens.size(0)).unsqueeze(0).long().to(self.device)

        max_seq_len = 2048
        max_context_len = max_seq_len - max_generation_len
        
        if curr_tokens.size(1) >= max_context_len:
            raise ValueError(f"Context too long: {curr_tokens.size(1)} tokens. Maximum is {max_context_len} tokens.")

        print(f"  Generating up to {max_generation_len} audio frames...")
        
        for i in range(max_generation_len):
            sample = self._model.generate_frame(curr_tokens, curr_tokens_mask, curr_pos, temperature, topk)
            
            if torch.all(sample == 0):
                print(f"  EOS at frame {i}")
                break

            samples.append(sample)
            
            # Progress indicator every 100 frames
            if (i + 1) % 100 == 0:
                print(f"  Progress: {i + 1}/{max_generation_len} frames")

            curr_tokens = torch.cat([sample, torch.zeros(1, 1).long().to(self.device)], dim=1).unsqueeze(1)
            curr_tokens_mask = torch.cat(
                [torch.ones_like(sample).bool(), torch.zeros(1, 1).bool().to(self.device)], dim=1
            ).unsqueeze(1)
            curr_pos = curr_pos[:, -1:] + 1

        if len(samples) == 0:
            print("  ⚠ Warning: No samples generated, returning silence")
            return torch.zeros(self.sample_rate).to(self.device)
        
        print(f"  Generated {len(samples)} audio frames")
        print(f"  Decoding audio...")
        
        # Decode audio
        audio = self._audio_tokenizer.decode(torch.stack(samples).permute(1, 2, 0)).squeeze(0).squeeze(0)
        
        print(f"  ✓ Audio shape: {audio.shape}")
        print(f"  ✓ Audio duration: {len(audio) / self.sample_rate:.2f}s")
        print(f"  ✓ Audio range: [{audio.min():.3f}, {audio.max():.3f}]")
        
        return audio
