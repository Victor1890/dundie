"""Full pipeline test: VAD -> STT -> LLM -> TTS.

Simulates the complete voice assistant loop:
  Input Audio -> STT -> LLM -> TTS -> Output Audio (WAV)

Usage:
  python test/test_full_pipeline.py

Prerequisites:
  - Input WAV in recordings/voice_avatar_session_id.wav
  - LLM server running (LM Studio) at http://localhost:1234
"""

import asyncio
import os
import sys
import time
import wave

import numpy as np
import soundfile as sf
import torch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

os.environ["HF_TOKEN"] = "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"

from config import AppConfig, RMSVADConfig, get_device
from engine.conversation import ConversationManager
from engine.llm import LLMEngine
from engine.stt import SpeechToText
from engine.tts_csm import TextToSpeech
from engine.vad import SpeechState, VADEngine

AUDIO_FILE = os.path.join(
    os.path.dirname(__file__), "..", "..", "recordings", "voice_avatar_session_id.wav"
)

CHUNK_MS = 32
SAMPLE_RATE = 24000
OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "tts_audio_raw")

SYSTEM_PROMPT = (
    "You are a helpful voice assistant named Emma. "
    "Reply concisely in 1-2 sentences. "
    "Speak naturally, as if having a conversation."
)


def save_wav(audio: np.ndarray, path: str, sample_rate: int = SAMPLE_RATE) -> None:
    """Save float32 audio as WAV file."""
    audio_int16 = (audio * 32767).clip(-32768, 32767).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(audio_int16.tobytes())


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


async def run_full_pipeline(audio: torch.Tensor, config: AppConfig):
    """Run VAD -> STT -> LLM -> TTS on audio chunks."""
    vad = VADEngine(RMSVADConfig())
    stt = SpeechToText(config.stt)
    llm = LLMEngine(config.llm)
    tts = TextToSpeech(config.tts)
    conversation = ConversationManager()

    chunk_size = int(SAMPLE_RATE * CHUNK_MS / 1000)
    total_chunks = (len(audio) + chunk_size - 1) // chunk_size

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    # Pad audio with 1s silence to ensure VAD detects end of last phrase
    silence_pad = torch.zeros(SAMPLE_RATE)
    audio = torch.cat([audio, silence_pad])

    print(f"\n{'=' * 60}")
    print("FULL PIPELINE: VAD -> STT -> LLM -> TTS")
    print(f"{'=' * 60}")
    print(f"  Chunks: {total_chunks} @ {CHUNK_MS}ms each")
    print(f"  Output: {OUTPUT_DIR}")
    print(f"{'=' * 60}\n")

    t0 = time.perf_counter()
    stt_total_ms = 0.0
    llm_total_ms = 0.0
    tts_total_ms = 0.0
    turns = 0
    all_audio: list[np.ndarray] = []  # Collect all TTS audio for combined output

    async def process_turn(speech_audio: torch.Tensor, turn_num: int):
        nonlocal stt_total_ms, llm_total_ms, tts_total_ms, turns

        turn_t0 = time.perf_counter()
        print(f"\n--- Turn {turn_num} ---")

        # --- STT ---
        print(f"  [STT] Transcribing ({len(speech_audio)} samples)...")
        stt_start = time.perf_counter()
        stt_result = stt.transcribe(speech_audio)
        stt_ms = (time.perf_counter() - stt_start) * 1000
        stt_total_ms += stt_ms

        print(f'  [STT] Text: "{stt_result.text}" ({stt_ms:.0f}ms)')

        if not stt_result.text.strip():
            print("  [STT] Empty transcript, skipping turn")
            return

        # --- LLM ---
        conversation.user_started_speaking()
        conversation.user_stopped_speaking(stt_result.text)
        context = conversation.get_context()
        turns += 1

        print("  [LLM] Generating response...")
        llm_start = time.perf_counter()

        print("  [LLM] Response: ", end="", flush=True)
        full_response = []
        async for token in llm.generate_stream(
            context,
            system_prompt=SYSTEM_PROMPT,
        ):
            print(token, end="", flush=True)
            full_response.append(token)
        print()

        llm_ms = (time.perf_counter() - llm_start) * 1000
        llm_total_ms += llm_ms

        response_text = "".join(full_response)
        conversation.assistant_started_speaking()
        conversation.assistant_stopped_speaking(response_text)

        print(f"  [LLM] Done ({llm_ms:.0f}ms)")

        # --- TTS ---
        print("  [TTS] Synthesizing audio...")
        tts_start = time.perf_counter()

        result = await asyncio.to_thread(tts.synthesize, response_text)

        tts_ms = (time.perf_counter() - tts_start) * 1000
        tts_total_ms += tts_ms

        print(
            f"  [TTS] Audio: {result.duration_ms:.0f}ms ({len(result.audio)} samples)"
        )
        print(
            f"  [TTS] Latency: {tts_ms:.0f}ms | RTF: {tts_ms / result.duration_ms:.2f}x"
        )

        # Save output WAV
        output_file = os.path.join(OUTPUT_DIR, f"pipeline_turn_{turn_num:02d}.wav")
        save_wav(result.audio, output_file)
        all_audio.append(result.audio)  # Collect for combined output
        print(f"  [TTS] Saved: {os.path.basename(output_file)}")

        turn_total_ms = (time.perf_counter() - turn_t0) * 1000
        print(f"  [Turn {turn_num}] Total: {turn_total_ms:.0f}ms")
        print(f"    STT: {stt_ms:.0f}ms | LLM: {llm_ms:.0f}ms | TTS: {tts_ms:.0f}ms")

    # Process audio chunks through VAD
    turn_count = 0
    for i in range(0, len(audio), chunk_size):
        chunk = audio[i : i + chunk_size]
        if len(chunk) < chunk_size:
            chunk = torch.nn.functional.pad(chunk, (0, chunk_size - len(chunk)))

        vad_result = vad.process(chunk)
        timestamp = i / SAMPLE_RATE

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

            turn_count += 1
            await process_turn(vad_result.audio_chunk, turn_count)

    # Handle EOF: if VAD is still in speech state, process remaining audio
    vad_stats = vad.stats
    if vad_stats.get("is_speech") and vad_stats.get("buffer_size", 0) > 0:
        print(
            f"\n[EOF] VAD still has pending speech (buffer_size={vad_stats['buffer_size']})"
        )
        # Force reset to get any remaining audio
        vad.reset()

    # --- Summary ---
    total_ms = (time.perf_counter() - t0) * 1000
    input_duration_s = len(audio) / SAMPLE_RATE

    print(f"\n{'=' * 60}")
    print("SUMMARY")
    print(f"{'=' * 60}")
    print(f"  Turns:          {turns}")
    print(f"  Input duration: {input_duration_s:.2f}s")
    print(f"  Total time:     {total_ms:.0f}ms")
    print("  ")
    print(f"  STT total:      {stt_total_ms:.0f}ms")
    print(f"  LLM total:      {llm_total_ms:.0f}ms")
    print(f"  TTS total:      {tts_total_ms:.0f}ms")
    print("  ")
    print(f"  Pipeline RTF:   {total_ms / (input_duration_s * 1000):.2f}x")
    print(f"{'=' * 60}")

    # Save combined WAV file with all turns
    if all_audio:
        combined_audio = np.concatenate(all_audio)
        combined_file = os.path.join(OUTPUT_DIR, "pipeline_combined.wav")
        save_wav(combined_audio, combined_file)
        combined_duration_ms = (len(combined_audio) / SAMPLE_RATE) * 1000
        print(f"\n  Combined audio: {combined_file}")
        print(
            f"  Combined duration: {combined_duration_ms:.0f}ms ({len(combined_audio)} samples)"
        )

    # Cleanup
    await llm.close()
    await tts.close()


async def main():
    config = AppConfig(vad_type="rms")

    device = get_device() if config.stt.device == "auto" else config.stt.device
    print(f"Device: {device}")
    print(f"LLM:   {config.llm.model_id} @ {config.llm.base_url}")
    print(f"TTS:   {config.tts.model_id} (dtype={config.tts.dtype})")

    if not os.path.exists(AUDIO_FILE):
        print(f"\nERROR: Input audio not found: {AUDIO_FILE}")
        print("  Place a WAV file in recordings/voice_avatar_session_id.wav")
        return

    audio = load_audio(AUDIO_FILE)
    await run_full_pipeline(audio, config)


if __name__ == "__main__":
    asyncio.run(main())
