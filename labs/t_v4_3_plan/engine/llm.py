"""LLM engine using OpenAI-compatible API."""

from __future__ import annotations

import json
import time
from collections.abc import AsyncIterator
from dataclasses import dataclass

import httpx
from config import LLMConfig


@dataclass(frozen=True)
class LLMResponse:
    """Result of LLM generation."""

    text: str
    latency_ms: float
    tokens_generated: int
    model: str


@dataclass
class ConversationTurn:
    """A single turn in conversation."""

    role: str
    content: str


class LLMEngine:
    """OpenAI-compatible LLM client with streaming support.

    Uses httpx.AsyncClient for non-blocking API calls.
    Handles timeouts and connection errors gracefully.
    """

    def __init__(self, config: LLMConfig):
        self._config = config
        self._client = httpx.AsyncClient(
            base_url=self._config.base_url,
            headers={
                "Authorization": f"Bearer {self._config.api_key}",
                "Content-Type": "application/json",
            },
            timeout=httpx.Timeout(self._config.timeout_s),
        )

    async def generate(
        self,
        messages: list[ConversationTurn],
        system_prompt: str | None = None,
    ) -> LLMResponse:
        """Generate a response from the LLM.

        Args:
            messages: Conversation history.
            system_prompt: Override system prompt (optional).

        Returns:
            LLMResponse with generated text and metadata.
        """

        if not self._client:
            raise RuntimeError("Client is not initialized")

        start_time = time.perf_counter()

        formatted_messages = []

        if system_prompt:
            formatted_messages.append({"role": "system", "content": system_prompt})

        for turn in messages:
            formatted_messages.append({"role": turn.role, "content": turn.content})

        try:
            response = await self._client.post(
                "/v1/chat/completions",
                json={
                    "model": self._config.model_id,
                    "messages": formatted_messages,
                    "temperature": self._config.temperature,
                    "max_tokens": self._config.max_new_tokens,
                    "stream": False,
                },
            )
            response.raise_for_status()
            result = response.json()

            text = result["choices"][0]["message"]["content"]
            tokens_generated = result.get("usage", {}).get("completion_tokens", 0)

        except httpx.TimeoutException:
            text = "I'm sorry, I took too long to respond."
            tokens_generated = 0
        except httpx.HTTPStatusError as e:
            text = f"Error: {e.response.status_code}"
            tokens_generated = 0
        except Exception:
            text = "Sorry, something went wrong."
            tokens_generated = 0

        latency_ms = (time.perf_counter() - start_time) * 1000

        return LLMResponse(
            text=text,
            latency_ms=latency_ms,
            tokens_generated=tokens_generated,
            model=self._config.model_id,
        )

    async def generate_stream(
        self,
        messages: list[ConversationTurn],
        system_prompt: str | None = None,
    ) -> AsyncIterator[str]:
        """Generate a streaming response from the LLM.

        Args:
            messages: Conversation history.
            system_prompt: Override system prompt (optional).

        Yields:
            Text chunks as they are generated.
        """

        if not self._client:
            raise RuntimeError("Client is not initialized")

        formatted_messages = []

        if system_prompt:
            formatted_messages.append({"role": "system", "content": system_prompt})

        for turn in messages:
            formatted_messages.append({"role": turn.role, "content": turn.content})

        try:
            async with self._client.stream(
                "POST",
                "/v1/chat/completions",
                json={
                    "model": self._config.model_id,
                    "messages": formatted_messages,
                    "temperature": self._config.temperature,
                    "max_tokens": self._config.max_new_tokens,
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
                            yield delta

        except httpx.TimeoutException:
            yield "I'm sorry, I took too long to respond."
        except Exception:
            yield "Sorry, something went wrong."

    async def close(self) -> None:
        """Close the HTTP client."""
        if self._client is not None:
            await self._client.aclose()
            self._client = None
