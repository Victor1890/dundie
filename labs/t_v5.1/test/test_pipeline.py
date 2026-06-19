"""End-to-end pipeline test: VAD -> STT -> LLM.

Simulates real-time audio streaming by feeding chunks from a file
through the full voice assistant pipeline.
"""

import asyncio
import os
import sys
import time

import soundfile as sf
import torch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from config import AppConfig, get_device
from engine.conversation import ConversationManager
from engine.llm import ConversationTurn, LLMEngine
from engine.stt import SpeechToText
from engine.vad import SpeechState, VADEngine

AUDIO_FILE = os.path.join(
    os.path.dirname(__file__), "..", "..", "recordings", "voice_avatar_session_id.wav"
)

CHUNK_MS = 32  # VAD processes 32ms chunks
SAMPLE_RATE = 24000  # Pipeline expects 24kHz


def load_audio(path: str) -> torch.Tensor:
    """Load audio and resample to 24kHz if needed."""
    audio, sr = sf.read(path, dtype="float32")
    if audio.ndim > 1:
        audio = audio.mean(axis=1)
    audio = torch.from_numpy(audio)

    print(f"Loaded: {path}")
    print(f"  Sample rate: {sr} Hz | Duration: {len(audio) / sr:.2f}s")

    if sr != SAMPLE_RATE:
        target_len = int(len(audio) * SAMPLE_RATE / sr)
        audio = torch.nn.functional.interpolate(
            audio.unsqueeze(0).unsqueeze(0),
            size=target_len,
            mode="linear",
            align_corners=False,
        ).squeeze()
        print(f"  Resampled to {SAMPLE_RATE} Hz ({len(audio)} samples)")

    return audio


async def run_pipeline(audio: torch.Tensor, config: AppConfig):
    """Run VAD -> STT -> LLM on audio chunks."""
    vad = VADEngine(config.vad)
    stt = SpeechToText(config.stt)
    llm = LLMEngine(config.llm)
    conversation = ConversationManager()

    chunk_size = int(SAMPLE_RATE * CHUNK_MS / 1000)  # samples per chunk
    total_chunks = (len(audio) + chunk_size - 1) // chunk_size

    print(f"\nPipeline: {total_chunks} chunks @ {CHUNK_MS}ms each\n")
    print("=" * 60)

    t0 = time.perf_counter()
    stt_total_ms = 0.0
    llm_total_ms = 0.0
    turns = 0

    for i in range(0, len(audio), chunk_size):
        chunk = audio[i : i + chunk_size]
        if len(chunk) < chunk_size:
            chunk = torch.nn.functional.pad(chunk, (0, chunk_size - len(chunk)))

        vad_result = vad.process(chunk)
        timestamp = i / SAMPLE_RATE

        # Log speech events
        if vad_result.state == SpeechState.JUST_STARTED:
            print(
                f"\n[{timestamp:6.2f}s] SPEECH START (RMS: {vad_result.confidence:.0f})"
            )

        elif vad_result.state == SpeechState.JUST_ENDED:
            print(
                f"[{timestamp:6.2f}s] SPEECH END   (RMS: {vad_result.confidence:.0f})"
            )

            if vad_result.audio_chunk is None:
                continue

            # --- STT ---
            print(f"  -> STT processing ({len(vad_result.audio_chunk)} samples)...")
            stt_start = time.perf_counter()
            stt_result = stt.transcribe(vad_result.audio_chunk)
            stt_ms = (time.perf_counter() - stt_start) * 1000
            stt_total_ms += stt_ms

            print(f'  -> Transcript: "{stt_result.text}" ({stt_ms:.0f}ms)')

            if not stt_result.text.strip():
                print("  -> (empty, skipping LLM)")
                continue

            # --- LLM ---
            conversation.user_started_speaking()
            conversation.user_stopped_speaking(stt_result.text)

            context = conversation.get_context()
            turns += 1

            print(f"  -> LLM generating...")
            llm_start = time.perf_counter()

            # Use streaming for visibility
            print(f"  -> Response: ", end="", flush=True)
            full_response = []
            async for token in llm.generate_stream(
                [ConversationTurn(**m) for m in context],
                system_prompt="You are a helpful voice assistant. Reply concisely.",
            ):
                print(token, end="", flush=True)
                full_response.append(token)
            print()

            llm_ms = (time.perf_counter() - llm_start) * 1000
            llm_total_ms += llm_ms

            response_text = "".join(full_response)
            conversation.assistant_started_speaking()
            conversation.assistant_stopped_speaking(response_text)

            print(f"  -> LLM done ({llm_ms:.0f}ms)")
            print("-" * 60)

    # Flush remaining speech at EOF (file ended during speech)
    if vad._state == "RECORDING" and vad._current_phrase:
        print(f"\n[EOF] Flushing remaining speech ({len(vad._current_phrase)} bytes)")
        import numpy as np

        completed = bytes(vad._current_phrase)
        samples = np.frombuffer(completed, dtype=np.int16).astype(np.float32) / 32768.0
        audio_chunk = torch.from_numpy(samples)
        vad._state = "WAITING"
        vad._current_phrase = bytearray()

        print(f"  -> STT processing ({len(audio_chunk)} samples)...")
        stt_start = time.perf_counter()
        stt_result = stt.transcribe(audio_chunk)
        stt_ms = (time.perf_counter() - stt_start) * 1000
        stt_total_ms += stt_ms

        print(f'  -> Transcript: "{stt_result.text}" ({stt_ms:.0f}ms)')

        if stt_result.text.strip():
            conversation.user_started_speaking()
            conversation.user_stopped_speaking(stt_result.text)

            context = conversation.get_context()
            turns += 1

            print(f"  -> LLM generating...")
            llm_start = time.perf_counter()

            print(f"  -> Response: ", end="", flush=True)
            full_response = []
            async for token in llm.generate_stream(
                [ConversationTurn(**m) for m in context],
                system_prompt="You are a helpful voice assistant. Reply concisely.",
            ):
                print(token, end="", flush=True)
                full_response.append(token)
            print()

            llm_ms = (time.perf_counter() - llm_start) * 1000
            llm_total_ms += llm_ms

            response_text = "".join(full_response)
            conversation.assistant_started_speaking()
            conversation.assistant_stopped_speaking(response_text)

            print(f"  -> LLM done ({llm_ms:.0f}ms)")
            print("-" * 60)

    total_ms = (time.perf_counter() - t0) * 1000

    print(f"\n{'=' * 60}")
    print(f"Summary:")
    print(f"  Turns:      {turns}")
    print(f"  Total time: {total_ms:.0f}ms")
    print(f"  STT total:  {stt_total_ms:.0f}ms")
    print(f"  LLM total:  {llm_total_ms:.0f}ms")
    print(
        f"  Pipeline:   {total_ms / (len(audio) / SAMPLE_RATE) * 100:.0f}% of real-time"
    )

    await llm.close()


async def main():
    config = AppConfig()

    device = get_device() if config.stt.device == "auto" else config.stt.device
    print(f"Device: {device}")
    print(f"LLM:   {config.llm.model_id} @ {config.llm.base_url}")

    if not config.llm.api_key:
        print("\nWARNING: No LLM API key set. STT will run but LLM will fail.")
        print("  Set OPENAI_API_KEY or configure LLMConfig.api_key\n")

    audio = load_audio(AUDIO_FILE)
    await run_pipeline(audio, config)


if __name__ == "__main__":
    asyncio.run(main())
