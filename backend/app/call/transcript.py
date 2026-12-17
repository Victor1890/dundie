"""Learner transcript (spec section 6): volume-detected utterances, faster-whisper on CPU.

Input is the browser's float32 24 kHz audio. Time is counted in samples, so detection
does not depend on when chunks arrive. Transcription runs in a thread and never blocks
`feed()`; one runs and one waits, older waiting audio is dropped.
"""

from __future__ import annotations

import asyncio
import logging
import math
from collections.abc import Awaitable, Callable
from datetime import datetime, timedelta, timezone
from typing import Any

import numpy as np

logger = logging.getLogger(__name__)

SAMPLE_RATE = 24000
WHISPER_RATE = 16000
SPEECH_LEVEL = 0.02  # RMS of a chunk that counts as the learner talking
QUIET_SAMPLES = int(0.7 * SAMPLE_RATE)
MAX_UTTERANCE_SAMPLES = 20 * SAMPLE_RATE

_model: Any = None


def transcribe_cpu(audio: np.ndarray) -> tuple[str, float]:
    """faster-whisper `small.en`, int8, 4 CPU threads. Returns (text, confidence)."""
    global _model
    if _model is None:
        from faster_whisper import WhisperModel

        _model = WhisperModel("small.en", device="cpu", compute_type="int8", cpu_threads=4)
    n = int(len(audio) * WHISPER_RATE / SAMPLE_RATE)
    x = np.interp(np.linspace(0, len(audio) - 1, n), np.arange(len(audio)), audio)
    segments, _ = _model.transcribe(x.astype("float32"), language="en", beam_size=1)
    segs = list(segments)
    text = " ".join(s.text.strip() for s in segs).strip()
    if not segs:
        return "", 0.0
    return text, math.exp(sum(s.avg_logprob for s in segs) / len(segs))


class UtteranceDetector:
    """Cuts the microphone stream into utterances by volume."""

    def __init__(
        self,
        on_utterance: Callable[[np.ndarray, datetime], None],
        on_speech: Callable[[], None] | None = None,
    ) -> None:
        self._emit = on_utterance
        self._on_speech = on_speech
        self._chunks: list[np.ndarray] = []
        self._len = 0
        self._quiet = 0
        self._started: datetime | None = None

    def feed(self, data: bytes) -> None:
        x = np.frombuffer(data[: len(data) // 4 * 4], dtype="<f4")
        if not len(x):
            return
        if float(np.sqrt(np.mean(x * x))) >= SPEECH_LEVEL:
            if self._on_speech:
                self._on_speech()
            if self._started is None:
                self._started = datetime.now(timezone.utc) - timedelta(seconds=len(x) / SAMPLE_RATE)
            self._quiet = 0
        elif self._started is None:
            return
        else:
            self._quiet += len(x)
        self._chunks.append(x)
        self._len += len(x)
        if self._quiet >= QUIET_SAMPLES or self._len >= MAX_UTTERANCE_SAMPLES:
            self.flush()

    def flush(self) -> None:
        """End the open utterance now."""
        if self._started is not None:
            self._emit(np.concatenate(self._chunks), self._started)
        self._chunks, self._len, self._quiet, self._started = [], 0, 0, None


class LearnerTranscript:
    """Detector plus the one-running-one-waiting transcription queue."""

    def __init__(
        self,
        on_text: Callable[[str, float, datetime], Awaitable[None]],
        transcribe: Callable[[np.ndarray], tuple[str, float]] = transcribe_cpu,
        on_speech: Callable[[], None] | None = None,
    ) -> None:
        self._on_text = on_text
        self._transcribe = transcribe
        self._detector = UtteranceDetector(self._submit, on_speech)
        self._running: asyncio.Task[None] | None = None
        self._waiting: tuple[np.ndarray, datetime] | None = None

    def feed(self, data: bytes) -> None:
        self._detector.feed(data)

    def _submit(self, audio: np.ndarray, started: datetime) -> None:
        if self._running is None:
            self._running = asyncio.create_task(self._work(audio, started))
        else:
            self._waiting = (audio, started)  # replaces an older waiting one

    async def _work(self, audio: np.ndarray, started: datetime) -> None:
        try:
            while True:
                try:
                    text, conf = await asyncio.to_thread(self._transcribe, audio)
                    if text:
                        await self._on_text(text, conf, started)
                except Exception:
                    logger.exception("Learner transcription failed")
                if self._waiting is None:
                    return
                (audio, started), self._waiting = self._waiting, None
        finally:
            self._running = None

    async def close(self) -> None:
        """Call ended: transcribe the open utterance and let the queue finish."""
        self._detector.flush()
        if self._running:
            await self._running
