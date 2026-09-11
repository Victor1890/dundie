"""Grammar analysis engine using the same LLM backend."""

from __future__ import annotations

import json
import logging
import time

import httpx
from config import GrammarConfig, LLMConfig
from models import GrammarInsight

logger = logging.getLogger(__name__)


class GrammarAnalyzer:
    """Analyzes user text for grammar corrections and vocabulary suggestions.

    Uses the same OpenAI-compatible endpoint as the main LLM, with a
    dedicated grammar-focused prompt.
    """

    def __init__(self, grammar_config: GrammarConfig, llm_config: LLMConfig) -> None:
        self._config = grammar_config
        self._client: httpx.AsyncClient | None = httpx.AsyncClient(
            base_url=llm_config.base_url,
            headers={
                "Authorization": f"Bearer {llm_config.api_key}",
                "Content-Type": "application/json",
            },
            timeout=httpx.Timeout(grammar_config.timeout_s),
        )
        self._model = grammar_config.model_id or llm_config.model_id

    async def analyze(self, text: str) -> GrammarInsight:
        """Analyze text for grammar issues.

        Args:
            text: User's spoken text to analyze.

        Returns:
            GrammarInsight with corrections and suggestions.
        """
        start = time.perf_counter()

        try:
            messages = [
                {"role": "system", "content": self._config.system_prompt},
                {"role": "user", "content": text},
            ]

            accumulated: list[str] = []
            async with self._client.stream(
                "POST",
                "/chat/completions",
                json={
                    "model": self._model,
                    "messages": messages,
                    "temperature": self._config.temperature,
                    "stream": True,
                },
            ) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if line.startswith("data: "):
                        data = line[6:]
                        if data.strip() == "[DONE]":
                            break
                        chunk = json.loads(data)
                        delta = chunk["choices"][0].get("delta", {}).get("content", "")
                        if delta:
                            accumulated.append(delta)

            content = "".join(accumulated)
            result = self._parse_response(content, text)

            latency_ms = (time.perf_counter() - start) * 1000
            return GrammarInsight(
                original=text,
                corrected=result.get("corrected", text),
                suggestions=result.get("suggestions", []),
                latency_ms=latency_ms,
            )

        except Exception:
            logger.exception("Grammar analysis failed")
            latency_ms = (time.perf_counter() - start) * 1000
            return GrammarInsight(
                original=text,
                corrected=text,
                suggestions=[],
                latency_ms=latency_ms,
            )

    def _parse_response(self, content: str, fallback_text: str) -> dict:
        """Parse LLM JSON response, handling markdown fences and errors."""
        cleaned = content.strip()
        if cleaned.startswith("```"):
            lines = cleaned.split("\n")
            lines = [line for line in lines if not line.strip().startswith("```")]
            cleaned = "\n".join(lines)

        try:
            return json.loads(cleaned)
        except json.JSONDecodeError:
            logger.warning("Failed to parse grammar response as JSON")
            return {"corrected": fallback_text, "suggestions": []}

    async def close(self) -> None:
        """Close the HTTP client."""
        if self._client is not None:
            await self._client.aclose()
            self._client = None
