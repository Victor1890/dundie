"""Hallucination filter for STT output.

Filters out low-confidence, repetitive, and known-artifact transcriptions
before they reach the LLM.
"""

from __future__ import annotations

from collections import deque

from config import FilterConfig
from engine.protocols import TranscriptionResult

KNOWN_ARTIFACTS = [
    "thank you for watching",
    "subscribe",
    "please subscribe",
    "thanks for watching",
    "like and subscribe",
    "click the bell",
]


class HallucinationFilter:
    """Filters hallucinated or degenerate STT output.

    Checks: confidence threshold, repeated text, known artifact phrases.
    """

    def __init__(self, config: FilterConfig) -> None:
        self._config = config
        self._recent: deque[str] = deque(maxlen=max(1, config.max_repetition))

    def check(self, result: TranscriptionResult) -> TranscriptionResult | None:
        """Return *result* if it passes all checks, ``None`` if filtered."""
        if not self._config.enabled:
            return result

        text = result.text.strip()

        if not text:
            return None

        if result.confidence < self._config.min_confidence:
            return None

        lower = text.lower()
        for artifact in KNOWN_ARTIFACTS:
            if artifact in lower:
                return None

        self._recent.append(lower)
        if len(self._recent) >= self._config.max_repetition:
            if len(set(self._recent)) == 1:
                return None

        return result
