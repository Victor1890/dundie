"""
Phase 3 Verification Script
Tests: config, frame_aggregator, mimi_codec, vad_processor resampling,
       and full pipeline with real audio file.
Run: python test_phase3.py
"""
import sys
from pathlib import Path
import time
import numpy as np
import soundfile as sf
import librosa

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "t_v4_2"))

AUDIO_FILE = Path(__file__).resolve().parent.parent / "recordings" / "voice_avatar_session_id+1.wav"


def load_real_audio():
    """Load and resample real audio to 24kHz int16 bytes."""
    audio_np, sr = sf.read(AUDIO_FILE, dtype="int16")
    if sr != 24000:
        audio_float = audio_np.astype(np.float32) / 32768.0
        audio_24k = librosa.resample(audio_float, orig_sr=sr, target_sr=24000)
        audio_int16 = (audio_24k * 32768).astype(np.int16)
    else:
        audio_int16 = audio_np
    return audio_int16.tobytes()


# Load once at module level for all tests
REAL_AUDIO_BYTES = load_real_audio()


def test_config():
    """Verify config has correct 24kHz settings."""
    from config import config

    assert config.sample_rate == 24000, f"sample_rate should be 24000, got {config.sample_rate}"
    assert config.vad_sample_rate == 16000, f"vad_sample_rate should be 16000"
    assert config.samples_per_frame == 1920, f"samples_per_frame should be 1920"
    assert config.mimi_device == "cpu", f"mimi_device should be cpu"
    assert config.mimi_num_codebooks == 32, f"mimi_num_codebooks should be 32"
    print("[PASS] config.py")


def test_frame_aggregator():
    """Verify frame aggregator with real audio chunks."""
    from frame_aggregator import AudioFrameAggregator

    agg = AudioFrameAggregator()

    # Use real audio, split into variable-size chunks (simulating WebSocket)
    chunk1 = REAL_AUDIO_BYTES[:4096]
    chunk2 = REAL_AUDIO_BYTES[4096:8192]

    # Feed first chunk: 4096 bytes. 4096 / 3840 = 1 frame + 256 bytes remainder
    frames = agg.add_bytes(chunk1)
    assert len(frames) == 1, f"Expected 1 frame from chunk1, got {len(frames)}"
    assert len(
        frames[0]) == AudioFrameAggregator.BYTES_PER_FRAME, "Frame size wrong"

    # Feed second chunk: buffer has 256 + 4096 = 4352 bytes. 4352 / 3840 = 1 frame + 512 remainder
    frames2 = agg.add_bytes(chunk2)
    assert len(
        frames2) == 1, f"Expected 1 frame from chunk2, got {len(frames2)}"

    # Flush remaining
    remaining = agg.flush()
    assert remaining is not None, "Should have partial frame remaining"
    assert len(
        remaining) == 512, f"Expected 512 bytes remainder, got {len(remaining)}"

    # Reset
    agg.reset()
    assert len(agg._buffer) == 0, "Buffer should be empty after reset"

    print("[PASS] frame_aggregator.py")


def test_mimi_codec():
    """Verify Mimi loads and encodes/decodes real audio."""
    from mimi_codec import MimiCodec
    import torch

    t0 = time.time()
    codec = MimiCodec(device="cpu", num_codebooks=32)
    load_time = time.time() - t0

    assert codec.sample_rate == 24000, f"Mimi sample_rate should be 24000, got {codec.sample_rate}"

    # Take 80ms of real audio (1920 samples = 3840 bytes)
    frame_bytes = REAL_AUDIO_BYTES[:3840]
    audio_np = np.frombuffer(frame_bytes, dtype=np.int16).astype(np.float32) / 32768.0
    audio_tensor = torch.from_numpy(audio_np).unsqueeze(0).unsqueeze(0)

    # Encode
    t0 = time.time()
    codes = codec.encode(audio_tensor)
    encode_time = time.time() - t0

    assert codes.ndim == 3, f"codes should be 3D, got {codes.ndim}D"
    assert codes.shape[0] == 1, f"batch should be 1"
    assert codes.shape[1] == 32, f"num_quantizers should be 32, got {codes.shape[1]}"
    print(f"  codes shape: {codes.shape}")

    # Decode
    t0 = time.time()
    decoded = codec.decode(codes)
    decode_time = time.time() - t0

    assert decoded.ndim == 3, f"decoded should be 3D"
    assert decoded.abs().max() > 0, "Decoded audio should not be silent"
    print(f"  decoded shape: {decoded.shape}")
    print(
        f"  load={load_time:.1f}s  encode={encode_time*1000:.0f}ms  decode={decode_time*1000:.0f}ms")
    print("[PASS] mimi_codec.py")


def test_vad_resampling():
    """Verify VAD resamples real audio 24kHz to 16kHz correctly."""
    from vad_processor import VADProcessor
    from config import config

    vad = VADProcessor(
        sample_rate=config.sample_rate,
        vad_mode=config.vad_mode,
        frame_ms=config.frame_ms,
        max_phrase_chunks=config.max_phrase_chunks,
        min_silence_chunks=config.min_silence_chunks,
        pre_roll_chunks=config.pre_roll_chunks,
        vad_sample_rate=config.vad_sample_rate,
    )

    # Take 30ms of real audio at 24kHz = 720 samples = 1440 bytes
    frame_24k = REAL_AUDIO_BYTES[:1440]

    # Test resampling
    resampled = vad._resample_for_vad(frame_24k)
    expected_samples = int(720 * 16000 / 24000)  # 480 samples
    actual_samples = len(resampled) // 2  # int16 = 2 bytes
    assert actual_samples == expected_samples, f"Expected {expected_samples} samples, got {actual_samples}"

    # Test is_speech with resampling
    speech = vad.is_speech(frame_24k)
    assert isinstance(speech, bool), "is_speech should return bool"
    print(f"  is_speech={speech}")

    # Test VAD state creation
    state = vad.create_state()
    assert state.state == "WAITING"

    print("[PASS] vad_processor.py (resampling)")


def test_session_imports():
    """Verify session.py imports and class structure."""
    from session import WebSocketSession
    import inspect

    sig = inspect.signature(WebSocketSession.__init__)
    params = list(sig.parameters.keys())
    assert "frame_aggregator" in params, "Missing frame_aggregator param"
    assert "mimi_codec" in params, "Missing mimi_codec param"

    # Verify _codec_loop exists
    assert hasattr(WebSocketSession,
                   "_codec_loop"), "Missing _codec_loop method"

    print("[PASS] session.py")


def test_full_pipeline():
    """
    Full Phase 3 pipeline: real WAV -> resample -> frame_aggregator -> Mimi encode -> decode.
    """
    import torch
    from frame_aggregator import AudioFrameAggregator
    from mimi_codec import MimiCodec

    print(f"  Audio: {AUDIO_FILE.name} ({len(REAL_AUDIO_BYTES)//2} samples @ 24kHz)")

    t0 = time.time()
    codec = MimiCodec(device="cpu", num_codebooks=32)
    load_time = time.time() - t0

    agg = AudioFrameAggregator()
    total_frames = 0
    all_codes = []

    # Simulate WebSocket chunking (4096 bytes at a time)
    chunk_size = 4096
    encode_start = time.time()
    for i in range(0, len(REAL_AUDIO_BYTES), chunk_size):
        chunk = REAL_AUDIO_BYTES[i: i + chunk_size]
        frames = agg.add_bytes(chunk)
        for frame in frames:
            audio_np = np.frombuffer(frame, dtype=np.int16).astype(np.float32) / 32768.0
            audio_tensor = torch.from_numpy(audio_np).unsqueeze(0).unsqueeze(0)
            codes = codec.encode(audio_tensor)
            all_codes.append(codes)
            total_frames += 1
    encode_time = time.time() - encode_start

    # Decode first frame to verify round-trip
    t0 = time.time()
    decoded = codec.decode(all_codes[0])
    decode_time = time.time() - t0

    print(f"  Frames encoded: {total_frames}")
    print(f"  Codes shape: {all_codes[0].shape}")
    print(f"  Decoded shape: {decoded.shape}")
    print(f"  load={load_time:.1f}s  encode_total={encode_time:.1f}s  decode={decode_time*1000:.0f}ms")
    print("[PASS] full pipeline")


if __name__ == "__main__":
    print("=" * 60)
    print("Phase 3 Verification")
    print("=" * 60)

    test_config()
    test_frame_aggregator()
    test_mimi_codec()
    test_vad_resampling()
    test_session_imports()
    test_full_pipeline()

    print("=" * 60)
    print("ALL TESTS PASSED")
    print("=" * 60)
