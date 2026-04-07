from pathlib import Path
from typing import Dict, List, Literal, Optional, Tuple
import warnings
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
        enable_conversation: bool = False,
        use_torch_compile: bool = True,
    ):
        self.debug = debug
        self._model = model
        self._model.setup_caches(1)

        device = next(model.parameters()).device

        # Load tokenizer
        if self.debug:
            print(f"Tokenizer mode: {tokenizer_mode}")
        self._text_tokenizer = load_llama_tokenizer(local_tokenizer_path)

        # Initialize conversation engine if enabled
        if enable_conversation:
            try:
                self.conversation = LMStudioConversation(api_url=lm_studio.url, model=lm_studio.model)
            except Exception as e:
                print(f"Warning: LM Studio conversation engine not available: {e}")
                self.conversation = None

        # Load Mimi
        if self.debug:
            print("Loading Mimi codec...")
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

        self._loaded_prompts: Dict[str, Segment] = {}
        self._cached_prompt_tokens: Dict[str, Tuple[torch.Tensor, torch.Tensor]] = {}
        self.current_voice_prompt = None

        # Pre-allocate reusable tensors for the generation loop
        self._zero_1x1 = torch.zeros(1, 1, dtype=torch.long, device=device)
        self._true_1x1 = torch.ones(1, 1, dtype=torch.bool, device=device)
        self._false_1x1 = torch.zeros(1, 1, dtype=torch.bool, device=device)

        # Try torch.compile for faster inference
        if use_torch_compile:
            self._model.try_compile()

    def set_debug(self, debug: bool):
        self.debug = debug

    def set_voice_style(
        self,
        voice_prompt: Optional[Literal["conversational_a", "conversational_b"]] = None
    ):
        if voice_prompt is None:
            self.current_voice_prompt = None
            return

        if voice_prompt not in VoicePrompt.PROMPTS:
            raise ValueError(f"Invalid voice prompt: {voice_prompt}")

        if voice_prompt not in self._loaded_prompts:
            self._load_voice_prompt_audio(voice_prompt)

        self.current_voice_prompt = voice_prompt

    def _load_voice_prompt_audio(self, prompt_name: str) -> Segment:
        import torchaudio

        if prompt_name in self._loaded_prompts:
            return self._loaded_prompts[prompt_name]

        prompt_info = VoicePrompt.PROMPTS[prompt_name]
        prompt_file = self.csm_prompts_path / prompt_info["file"]

        if not prompt_file.exists():
            raise FileNotFoundError(f"Voice prompt not found: {prompt_file}")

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

        # Pre-tokenize and cache the segment tokens (biggest repeated cost)
        segment_tokens, segment_tokens_mask = self._tokenize_segment(segment)
        self._cached_prompt_tokens[prompt_name] = (segment_tokens, segment_tokens_mask)

        if self.debug:
            print(f"  Voice style '{prompt_name}' loaded and pre-tokenized")

        return segment

    def _tokenize_text_segment(self, prompt: str, speaker: int) -> Tuple[torch.Tensor, torch.Tensor]:
        text_tokens = self._text_tokenizer.encode(f"[{speaker}]{prompt}")

        text_frame = torch.zeros(len(text_tokens), 33, dtype=torch.long, device=self.device)
        text_frame_mask = torch.zeros(len(text_tokens), 33, dtype=torch.bool, device=self.device)
        text_frame[:, -1] = torch.tensor(text_tokens, device=self.device)
        text_frame_mask[:, -1] = True

        return text_frame, text_frame_mask

    def _tokenize_audio(self, audio: torch.Tensor) -> Tuple[torch.Tensor, torch.Tensor]:
        assert audio.ndim == 1, "Audio must be single channel"

        audio = audio.to(self.device)
        audio_tokens = self._audio_tokenizer.encode(audio.unsqueeze(0).unsqueeze(0))[0]

        eos_frame = torch.zeros(audio_tokens.size(0), 1, device=self.device)
        audio_tokens = torch.cat([audio_tokens, eos_frame], dim=1)

        audio_frame = torch.zeros(audio_tokens.size(1), 33, dtype=torch.long, device=self.device)
        audio_frame_mask = torch.zeros(audio_tokens.size(1), 33, dtype=torch.bool, device=self.device)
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
        if self.conversation is None:
            raise RuntimeError("Conversation not enabled")

        response_text = self.conversation.chat(user_message, system_prompt)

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
        if self.debug:
            print(f"Generating: '{prompt}' | speaker={speaker} | max={max_audio_length_ms}ms")

        self._model.reset_caches()

        max_generation_len = int(max_audio_length_ms / 80)
        tokens, tokens_mask = [], []

        # Use cached tokenized voice prompt if available
        voice_to_use = voice_style if voice_style is not None else self.current_voice_prompt
        if voice_to_use:
            if voice_to_use in self._cached_prompt_tokens:
                # Use pre-tokenized cache (avoids expensive Mimi encode)
                cached = self._cached_prompt_tokens[voice_to_use]
                tokens.append(cached[0])
                tokens_mask.append(cached[1])
            else:
                voice_segment = self._loaded_prompts.get(voice_to_use) or self._load_voice_prompt_audio(voice_to_use)
                segment_tokens, segment_tokens_mask = self._tokenize_segment(voice_segment)
                tokens.append(segment_tokens)
                tokens_mask.append(segment_tokens_mask)

        # Process context
        for segment in context:
            segment_tokens, segment_tokens_mask = self._tokenize_segment(segment)
            tokens.append(segment_tokens)
            tokens_mask.append(segment_tokens_mask)

        # Tokenize current text
        gen_segment_tokens, gen_segment_tokens_mask = self._tokenize_text_segment(prompt, speaker)
        tokens.append(gen_segment_tokens)
        tokens_mask.append(gen_segment_tokens_mask)

        prompt_tokens = torch.cat(tokens, dim=0).long()
        prompt_tokens_mask = torch.cat(tokens_mask, dim=0).bool()

        samples = []
        curr_tokens = prompt_tokens.unsqueeze(0)
        curr_tokens_mask = prompt_tokens_mask.unsqueeze(0)
        curr_pos = torch.arange(0, prompt_tokens.size(0), device=self.device).unsqueeze(0).long()

        max_seq_len = 2048
        max_context_len = max_seq_len - max_generation_len

        if curr_tokens.size(1) >= max_context_len:
            raise ValueError(f"Context too long: {curr_tokens.size(1)} tokens. Maximum is {max_context_len}.")

        # Pre-fetch reusable tensors (avoid per-frame allocation)
        zero_1x1 = self._zero_1x1
        true_1x1 = self._true_1x1
        false_1x1 = self._false_1x1

        for i in range(max_generation_len):
            sample = self._model.generate_frame(curr_tokens, curr_tokens_mask, curr_pos, temperature, topk)

            if torch.all(sample == 0):
                break

            samples.append(sample)

            curr_tokens = torch.cat([sample, zero_1x1], dim=1).unsqueeze(1)
            curr_tokens_mask = torch.cat(
                [torch.ones_like(sample, dtype=torch.bool), false_1x1], dim=1
            ).unsqueeze(1)
            curr_pos = curr_pos[:, -1:] + 1

        if len(samples) == 0:
            return torch.zeros(self.sample_rate, device=self.device)

        # Decode audio
        audio = self._audio_tokenizer.decode(
            torch.stack(samples).permute(1, 2, 0)
        ).squeeze(0).squeeze(0)

        if self.debug:
            print(f"  Generated {len(samples)} frames | {len(audio) / self.sample_rate:.2f}s")

        return audio
