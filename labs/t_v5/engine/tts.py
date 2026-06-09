"""Text-to-Speech using CSM-1B."""

from __future__ import annotations

import asyncio
import time
from collections.abc import AsyncIterator
from dataclasses import dataclass

import numpy as np
import torch
from config import TTSConfig, get_device


@dataclass(frozen=True)
class TTSResult:
    """Result of TTS processing."""

    audio: np.ndarray
    sample_rate: int
    duration_ms: float
    latency_ms: float


class TextToSpeech:
    """CSM-1B TTS with streaming audio output.

    Generates speech from text using Sesame's CSM-1B model.
    Supports conversational context for natural prosody.
    Outputs 24kHz float32 audio.
    """

    def __init__(self, config: TTSConfig) -> None:
        self._config = config
        self._device = get_device()
        self._model = None
        self._processor = None
        self._lock = asyncio.Lock()

    def _load_model(self) -> None:
        if self._model is not None:
            return

        from huggingface_hub import hf_hub_download
        from transformers import (
            AutoFeatureExtractor,
            AutoTokenizer,
            CsmForConditionalGeneration,
            CsmProcessor,
        )

        model_id = self._config.model_id

        tokenizer = AutoTokenizer.from_pretrained(model_id)
        feature_extractor = AutoFeatureExtractor.from_pretrained(model_id)

        # Load chat template from repo (missing from processor config)
        template_path = hf_hub_download(model_id, "chat_template.jinja")
        with open(template_path, "r", encoding="utf-8") as f:
            tokenizer.chat_template = f.read()

        self._processor = CsmProcessor(
            feature_extractor=feature_extractor,
            tokenizer=tokenizer,
        )

        self._model = CsmForConditionalGeneration.from_pretrained(
            model_id,
            device_map=self._device,
        )
        self._model.eval()

    def synthesize(
        self,
        text: str,
        context: list[dict] | None = None,
    ) -> TTSResult:
        """Synthesize speech from text.

        Args:
            text: Text to convert to speech.
            context: Optional conversation context [{"role": "0", "text": "..."}].

        Returns:
            TTSResult with audio waveform and metadata.
        """
        self._load_model()

        start_time = time.perf_counter()

        conversation = self._build_conversation(text, context)

        inputs = self._processor.apply_chat_template(
            conversation,
            tokenize=True,
            return_dict=True,
        ).to(self._device)

        with torch.no_grad():
            audio = self._model.generate(
                **inputs,
                output_audio=True,
                do_sample=self._config.do_sample,
                temperature=self._config.temperature,
                depth_decoder_do_sample=self._config.depth_decoder_do_sample,
                depth_decoder_temperature=self._config.depth_decoder_temperature,
            )

        audio_array = audio[0].cpu().float().numpy()
        duration_ms = (len(audio_array) / self._config.sample_rate) * 1000
        latency_ms = (time.perf_counter() - start_time) * 1000

        return TTSResult(
            audio=audio_array,
            sample_rate=self._config.sample_rate,
            duration_ms=duration_ms,
            latency_ms=latency_ms,
        )

    def _build_conversation(
        self,
        text: str,
        context: list[dict] | None = None,
    ) -> list[dict]:
        conversation = []

        if context:
            for turn in context[-self._config.max_context_turns :]:
                conversation.append(
                    {
                        "role": turn.get("role", "0"),
                        "content": [{"type": "text", "text": turn["text"]}],
                    }
                )

        conversation.append(
            {
                "role": "0",
                "content": [{"type": "text", "text": text}],
            }
        )

        return conversation

    async def synthesize_stream(
        self,
        text: str,
        context: list[dict] | None = None,
        chunk_size: int = 4800,
    ) -> AsyncIterator[bytes]:
        """Synthesize speech and stream audio chunks.

        Args:
            text: Text to convert to speech.
            context: Optional conversation context.
            chunk_size: Samples per chunk (default 4800 = 200ms at 24kHz).

        Yields:
            Binary audio chunks (float32 PCM).
        """
        async with self._lock:
            result = await asyncio.to_thread(self.synthesize, text, context)

        audio = result.audio
        total_samples = len(audio)

        for i in range(0, total_samples, chunk_size):
            chunk = audio[i : i + chunk_size]
            yield chunk.astype(np.float32).tobytes()

    def get_conversation_context(self, history: list) -> list[dict]:
        """Convert conversation history to CSM format.

        Args:
            history: List of Turn objects from ConversationManager.

        Returns:
            List of dicts formatted for CSM.
        """
        context = []
        for turn in history[-self._config.max_context_turns :]:
            context.append(
                {
                    "role": "0" if turn.speaker.value == "assistant" else "1",
                    "text": turn.text,
                }
            )
        return context

    async def close(self) -> None:
        """Release model resources."""
        self._model = None
        self._processor = None
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
