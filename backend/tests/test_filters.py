"""Tests for hallucination filter."""

from __future__ import annotations

import pytest

from config import FilterConfig
from engine.filters import HallucinationFilter
from engine.protocols import TranscriptionResult


def _result(text: str, confidence: float = 0.9) -> TranscriptionResult:
    return TranscriptionResult(text=text, confidence=confidence, duration_ms=100.0)


class TestConfidenceGate:
    def test_below_threshold_filtered(self):
        f = HallucinationFilter(FilterConfig(min_confidence=0.5))
        assert f.check(_result("hello", confidence=0.4)) is None

    def test_above_threshold_passes(self):
        f = HallucinationFilter(FilterConfig(min_confidence=0.5))
        assert f.check(_result("hello", confidence=0.6)) is not None

    def test_exact_threshold_passes(self):
        f = HallucinationFilter(FilterConfig(min_confidence=0.5))
        assert f.check(_result("hello", confidence=0.5)) is not None


class TestKnownArtifacts:
    @pytest.mark.parametrize(
        "text",
        [
            "Thank you for watching",
            "Please subscribe to my channel",
            "Like and subscribe!",
            "Thanks for watching!",
        ],
    )
    def test_artifacts_filtered(self, text: str):
        f = HallucinationFilter(FilterConfig())
        assert f.check(_result(text)) is None

    def test_normal_text_not_filtered(self):
        f = HallucinationFilter(FilterConfig())
        assert f.check(_result("How's the weather today?")) is not None


class TestRepetition:
    def test_same_text_repeated_3_times_filtered(self):
        f = HallucinationFilter(FilterConfig(max_repetition=3))
        assert f.check(_result("hello")) is not None
        assert f.check(_result("hello")) is not None
        assert f.check(_result("hello")) is None  # 3rd repeat

    def test_different_texts_not_filtered(self):
        f = HallucinationFilter(FilterConfig(max_repetition=3))
        assert f.check(_result("a")) is not None
        assert f.check(_result("b")) is not None
        assert f.check(_result("c")) is not None  # all different

    def test_repetition_window_resets(self):
        f = HallucinationFilter(FilterConfig(max_repetition=2))
        assert f.check(_result("x")) is not None
        assert f.check(_result("x")) is None  # 2nd repeat = filtered
        # New different text resets the window
        assert f.check(_result("y")) is not None


class TestDisabled:
    def test_all_pass_when_disabled(self):
        f = HallucinationFilter(FilterConfig(enabled=False))
        assert f.check(_result("subscribe")) is not None
        assert f.check(_result("", confidence=0.0)) is not None


class TestEmptyText:
    def test_empty_filtered(self):
        f = HallucinationFilter(FilterConfig())
        assert f.check(_result("")) is None
        assert f.check(_result("   ")) is None
