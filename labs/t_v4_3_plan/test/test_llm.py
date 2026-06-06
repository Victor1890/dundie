"""Test LLM engine with OpenAI-compatible API."""

import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from config import LLMConfig
from engine.llm import ConversationTurn, LLMEngine

API_KEY = os.environ.get("OPENAI_API_KEY", "lm-studio-api-key")
BASE_URL = os.environ.get("LLM_BASE_URL", "http://localhost:1234")
MODEL_ID = os.environ.get("LLM_MODEL_ID", "google/gemma-4-e2b")


def get_config() -> LLMConfig:
    if not API_KEY:
        print("WARNING: Set OPENAI_API_KEY env var to run this test.")
        print("  export OPENAI_API_KEY=sk-...")
        print("  Optionally set LLM_BASE_URL and LLM_MODEL_ID.\n")
    return LLMConfig(
        base_url=BASE_URL,
        api_key=API_KEY,
        model_id=MODEL_ID,
        temperature=0.7,
        max_new_tokens=10000,
        timeout_s=10.0,
    )


async def test_generate():
    """Test non-streaming generation."""
    config = get_config()
    engine = LLMEngine(config)

    messages = [
        ConversationTurn(
            role="user", content="You are Teacher English, tell me a short story."
        ),
    ]

    print("--- generate() ---")
    result = await engine.generate(messages, system_prompt="Be concise.")
    print(f'  Text:     "{result.text}"')
    print(f"  Latency:  {result.latency_ms:.0f}ms")
    print(f"  Tokens:   {result.tokens_generated}")
    print(f"  Model:    {result.model}")
    print()

    await engine.close()


async def test_generate_stream():
    """Test streaming generation."""
    config = get_config()
    engine = LLMEngine(config)

    messages = [
        ConversationTurn(
            role="user", content="You are Teacher English, tell me a short story."
        ),
    ]

    print("--- generate_stream() ---")
    full_text = []
    async for chunk in engine.generate_stream(messages, system_prompt="Be concise."):
        # print(f'  chunk: "{chunk}"')
        full_text.append(chunk)

    print(f'  Full:  "{"".join(full_text)}"')
    print()

    await engine.close()


async def main():
    await test_generate()
    await test_generate_stream()


if __name__ == "__main__":
    asyncio.run(main())
