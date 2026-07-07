"""Tests for structured error taxonomy."""

from __future__ import annotations

import pytest
from errors import ErrorCode
from models import ErrorMessage


class TestErrorCode:
    def test_all_codes_are_strings(self):
        for code in ErrorCode:
            assert isinstance(code.value, str)

    def test_expected_codes_exist(self):
        expected = {
            "llm_timeout",
            "llm_error",
            "stt_error",
            "tts_error",
            "internal_error",
        }
        actual = {code.value for code in ErrorCode}
        assert actual == expected


class TestErrorMessage:
    def test_model_dump_fields(self):
        msg = ErrorMessage(
            code=ErrorCode.LLM_ERROR,
            message="connection refused",
            retryable=True,
        )
        dump = msg.model_dump()
        assert dump["type"] == "error"
        assert dump["code"] == "llm_error"
        assert dump["message"] == "connection refused"
        assert dump["retryable"] is True

    def test_non_retryable(self):
        msg = ErrorMessage(
            code=ErrorCode.INTERNAL_ERROR,
            message="unexpected failure",
            retryable=False,
        )
        assert msg.retryable is False

    def test_roundtrip_validation(self):
        original = ErrorMessage(
            code=ErrorCode.TTS_ERROR,
            message="synthesis failed",
            retryable=True,
        )
        restored = ErrorMessage.model_validate(original.model_dump())
        assert restored == original
