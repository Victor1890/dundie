"""LLM engine using Ollama API."""

from __future__ import annotations

import time
from collections.abc import AsyncIterator
from dataclasses import dataclass, field

from config import LLMConfig

try:
    import httpx
except ImportError:
    httpx = None  # type: ignore[assignment]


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
    """Ollama LLM client with streaming support.

    Uses httpx.AsyncClient for non-blocking API calls.
    Handles timeouts and connection errors gracefully.
    """

    def __init__(self, config: LLMConfig) -> None:
        if httpx is None:
            raise ImportError("httpx is required for LLMEngine")

        self._config = config
        self._client: httpx.AsyncClient | None = None
        self._initialized = False

        # Performance tracking
        self._total_generations: int = 0
        self._total_time: float = 0.0
        self._total_tokens: int = 0

    async def initialize(self) -> None:
        """Verify Ollama connection and model availability."""
        if self._initialized:
            return

        self._client = httpx.AsyncClient(
            base_url=self._config.base_url,
            timeout=httpx.Timeout(self._config.timeout_s),
        )

        # Verify connection
        try:
            response = await self._client.get("/api/tags")
            response.raise_for_status()
            models = response.json().get("models", [])
            model_names = [m.get("name", "") for m in models]

            if self._config.model_id not in model_names:
                raise RuntimeError(
                    f"Model '{self._config.model_id}' not found. "
                    f"Available: {model_names}"
                )
        except httpx.ConnectError as e:
            raise RuntimeError(
                f"Cannot connect to Ollama at {self._config.base_url}. "
                f"Is Ollama running?"
            ) from e

        self._initialized = True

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
        if not self._initialized:
            await self.initialize()

        if self._client is None:
            raise RuntimeError("LLM client not initialized")

        start_time = time.perf_counter()

        # Build messages for Ollama
        ollama_messages = []

        # Add system prompt
        prompt = system_prompt or self._config.system_prompt
        if prompt:
            ollama_messages.append({"role": "system", "content": prompt})

        # Add conversation history
        for turn in messages:
            ollama_messages.append({"role": turn.role, "content": turn.content})

        # Call Ollama API
        try:
            response = await self._client.post(
                "/api/chat",
                json={
                    "model": self._config.model_id,
                    "messages": ollama_messages,
                    "stream": False,
                    "options": {
                        "temperature": self._config.temperature,
                        "num_predict": self._config.max_new_tokens,
                    },
                },
            )
            response.raise_for_status()
            result = response.json()

            text = result.get("message", {}).get("content", "")
            tokens_generated = result.get("eval_count", 0)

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

        # Update stats
        self._total_generations += 1
        self._total_time += latency_ms
        self._total_tokens += tokens_generated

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
        if not self._initialized:
            await self.initialize()

        if self._client is None:
            raise RuntimeError("LLM client not initialized")

        # Build messages for Ollama
        ollama_messages = []

        prompt = system_prompt or self._config.system_prompt
        if prompt:
            ollama_messages.append({"role": "system", "content": prompt})

        for turn in messages:
            ollama_messages.append({"role": turn.role, "content": turn.content})

        # Stream from Ollama API
        try:
            async with self._client.stream(
                "POST",
                "/api/chat",
                json={
                    "model": self._config.model_id,
                    "messages": ollama_messages,
                    "stream": True,
                    "options": {
                        "temperature": self._config.temperature,
                        "num_predict": self._config.max_new_tokens,
                    },
                },
            ) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if line:
                        import json

                        chunk = json.loads(line)
                        delta = chunk.get("message", {}).get("content", "")
                        if delta:
                            yield delta
                        if chunk.get("done", False):
                            break

        except httpx.TimeoutException:
            yield "I'm sorry, I took too long to respond."
        except Exception:
            yield "Sorry, something went wrong."

    async def close(self) -> None:
        """Close the HTTP client."""
        if self._client is not None:
            await self._client.aclose()
            self._client = None
            self._initialized = False

    @property
    def is_initialized(self) -> bool:
        """Check if client is ready."""
        return self._initialized

    @property
    def stats(self) -> dict:
        """Performance statistics."""
        avg_time = (
            self._total_time / self._total_generations
            if self._total_generations > 0
            else 0.0
        )
        return {
            "total_generations": self._total_generations,
            "total_time_ms": self._total_time,
            "avg_time_ms": avg_time,
            "total_tokens": self._total_tokens,
        }
