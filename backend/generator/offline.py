import os
from pathlib import Path
from typing import List, Literal, Optional
import warnings
from torch import Tuple
import torch
from generator.conversation import LMStudioConversation
from generator.schema import LMStudioPayload, Segment
from generator.tokenizer import HybridTokenizer, LMStudioTokenizer, load_llama_tokenizer
from models import Model
from moshi.models import loaders

class VoicePrompt:
    """CSM built-in voice prompts"""
    
    PROMPTS = {
        "conversational_a": {
            "file": "conversational_a.wav",
            "text": "like revising for an exam I'd have to try and like keep up the momentum",
            "description": "Casual, conversational voice",
            "speaker": 0,
        },
        "conversational_b": {
            "file": "conversational_b.wav",
            "text": "like a super Mario level. Like it's very like high detail.",
            "description": "Animated, expressive voice",
            "speaker": 1,
        },
    }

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
        debug: bool = True,
        enable_conversation: bool = False
    ):
        self.debug = debug
        self._model = model
        self._model.setup_caches(1)

        device = next(model.parameters()).device
        
        # Load tokenizer based on mode
        print(f"Tokenizer mode: {tokenizer_mode}")
        
        self._text_tokenizer = load_llama_tokenizer(local_tokenizer_path)
        
        # if tokenizer_mode == "lm_studio":
        #     # LM Studio only (will fail if not available)
        #     print("Using LM Studio API for tokenization...")
        #     self._text_tokenizer = LMStudioTokenizer(lm_studio.url)
            
        # elif tokenizer_mode == "local":
        #     # Local GPT-2 only
        #     print("Using local GPT-2 tokenizer...")
        #     from transformers import GPT2Tokenizer
            
        #     if local_tokenizer_path and os.path.exists(local_tokenizer_path):
        #         self._text_tokenizer = GPT2Tokenizer.from_pretrained(
        #             local_tokenizer_path, local_files_only=True
        #         )
        #     else:
        #         self._text_tokenizer = GPT2Tokenizer.from_pretrained(lm_studio.model)
            
        #     if self._text_tokenizer.pad_token is None:
        #         self._text_tokenizer.pad_token = self._text_tokenizer.eos_token
                
        # else:  # hybrid (default)
        #     # Try LM Studio, fallback to local
        #     print("Using hybrid tokenization (LM Studio → Local GPT-2)...")
        #     self._text_tokenizer = HybridTokenizer(lm_studio.url, local_tokenizer_path, lm_studio.model)
        
        # Initialize conversation engine if enabled
        if enable_conversation:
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
            # mimi_weight = hf_hub_download(loaders.DEFAULT_REPO, loaders.MIMI_NAME)
            # mimi = loaders.get_mimi(mimi_weight, device=device)
            
        mimi.set_num_codebooks(32)
        self._audio_tokenizer = mimi

        self.sample_rate = mimi.sample_rate
        self.device = device
        self.csm_prompts_path = Path(mimi_path).parent / "csm-1b" / "prompts"
        
        self._loaded_prompts = {}
        self.current_voice_prompt = None

    def set_debug(self, debug: bool):
        """Enable or disable debug mode for detailed generation logs"""
        self.debug = debug
        print(f"Debug mode {'enabled' if debug else 'disabled'}")

    def set_voice_style(
        self, 
        voice_prompt: Optional[Literal["conversational_a", "conversational_b"]] = None
    ):
        """Set voice style for all future generations"""
        if voice_prompt is None:
            print("  🎤 Voice style reset to default")
            self.current_voice_prompt = None
            return
        
        if voice_prompt not in VoicePrompt.PROMPTS:
            raise ValueError(f"Invalid voice prompt: {voice_prompt}")
        
        if voice_prompt not in self._loaded_prompts:
            self._load_voice_prompt_audio(voice_prompt)
        
        self.current_voice_prompt = voice_prompt
        prompt_info = VoicePrompt.PROMPTS[voice_prompt]
        print(f"  🎤 Voice style: {voice_prompt}")
        print(f"     {prompt_info['description']}")

    def _load_voice_prompt_audio(self, prompt_name: str) -> Segment:
        """Load voice prompt audio as style reference"""
        import torchaudio
        
        if prompt_name in self._loaded_prompts:
            return self._loaded_prompts[prompt_name]
        
        prompt_info = VoicePrompt.PROMPTS[prompt_name]
        prompt_file = self.csm_prompts_path / prompt_info["file"]
        
        if not prompt_file.exists():
            raise FileNotFoundError(f"Voice prompt not found: {prompt_file}")
        
        print(f"  📂 Loading voice style: {prompt_name}")
        
        audio_tensor, sample_rate = torchaudio.load(str(prompt_file))
        audio_tensor = audio_tensor.squeeze(0)
        
        if sample_rate != self.sample_rate:
            audio_tensor = torchaudio.functional.resample(
                audio_tensor,
                orig_freq=sample_rate,
                new_freq=self.sample_rate
            )
        
        segment = Segment(
            speaker=prompt_info["speaker"],
            text=prompt_info["text"],
            audio=audio_tensor
        )
        
        self._loaded_prompts[prompt_name] = segment
        print(f"  ✓ Voice style loaded")
        
        return segment
    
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
        voice_style: Optional[Literal["conversational_a", "conversational_b"]] = None,
        **generation_kwargs
    ) -> Tuple[str, torch.Tensor]:
        """Conversation + Speech generation"""

        if self.conversation is None:
            raise RuntimeError("Conversation not enabled")
        
        response_text = self.conversation.chat(user_message, system_prompt)
        
        print(f"\n🎤 Generating speech...")
        audio = self.generate(
            prompt=response_text,
            speaker=speaker,
            voice_style=voice_style,
            **generation_kwargs
        )
        
        return response_text, audio

    @torch.inference_mode()
    def generate(
        self,
        prompt: str,
        speaker: int,
        context: List[Segment],
        voice_style: Optional[Literal["conversational_a", "conversational_b"]] = None,
        max_audio_length_ms: float = 90_000,
        temperature: float = 0.9,
        topk: int = 50,
    ) -> torch.Tensor:
        """Generate speech audio from text"""
        
        print(f"\n{'='*60}")
        print(f"🔊 SPEECH GENERATION DEBUG")
        print(f"{'='*60}")
        print(f"Input text: '{prompt}'")
        print(f"Speaker: {speaker}")
        print(f"Max length: {max_audio_length_ms}ms")
        print(f"Temperature: {temperature}")
        print(f"Top-k: {topk}")
        
        self._model.reset_caches()

        max_generation_len = int(max_audio_length_ms / 80)
        tokens, tokens_mask = [], []
        
        # Add voice style prompt if specified
        voice_to_use = voice_style if voice_style is not None else self.current_voice_prompt
        if voice_to_use:
            voice_segment = self._loaded_prompts.get(voice_to_use) or self._load_voice_prompt_audio(voice_to_use)
            
            segment_tokens, segment_tokens_mask = self._tokenize_segment(voice_segment)
            tokens.append(segment_tokens)
            tokens_mask.append(segment_tokens_mask)
            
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

        if self.debug:
            print(f"\n  🔍 DEBUG: Prompt preparation")
            print(f"    Prompt tokens shape: {prompt_tokens.shape}")
            print(f"    Prompt mask shape: {prompt_tokens_mask.shape}")
            print(f"    Prompt tokens device: {prompt_tokens.device}")
            print(f"    Prompt tokens dtype: {prompt_tokens.dtype}")
            print(f"    First prompt token: {prompt_tokens[0]}")
            print(f"    Last prompt token: {prompt_tokens[-1]}")
            print(f"    Prompt tokens stats:")
            print(f"      Min: {prompt_tokens.min().item()}")
            print(f"      Max: {prompt_tokens.max().item()}")
            print(f"      Unique values: {torch.unique(prompt_tokens).numel()}")

        samples = []
        curr_tokens = prompt_tokens.unsqueeze(0)
        curr_tokens_mask = prompt_tokens_mask.unsqueeze(0)
        curr_pos = torch.arange(0, prompt_tokens.size(0)).unsqueeze(0).long().to(self.device)

        max_seq_len = 2048
        max_context_len = max_seq_len - max_generation_len
        
        if curr_tokens.size(1) >= max_context_len:
            raise ValueError(f"Context too long: {curr_tokens.size(1)} tokens. Maximum is {max_context_len} tokens.")

        print(f"\n  🎵 Starting audio frame generation...")
        print(f"    Max frames: {max_generation_len}")
        
        for i in range(max_generation_len):
            if self.debug and i < 5:  # Debug first 5 frames
                print(f"\n  🔍 DEBUG: Frame {i}")
                print(f"    curr_tokens shape: {curr_tokens.shape}")
                print(f"    curr_tokens_mask shape: {curr_tokens_mask.shape}")
                print(f"    curr_pos: {curr_pos}")
                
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
