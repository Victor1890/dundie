# Spec: Apple Silicon TTS Support

## Problem

The TTS module (`app/core/tts.py`) is CUDA-only. It imports `faster-qwen3-tts` which requires CUDA graphs for streaming. On Apple Silicon, this fails. The project needs to run on M-series Macs for development and small-scale deployment.

**Current state:**
- `faster-qwen3-tts` pinned to fork `Victor1890/faster-qwen3-tts@feat/mlx-silicon` (MPS claim unverified)
- `config.py:123` `get_device()` only checks CUDA, never selects MPS
- `tts.py:19` imports `FasterQwen3TTS` and `get_optimal_device` from the fork
- `tts.py:59` loads model with `device=get_optimal_device()` — if fork's MPS is broken, crashes
- Streaming via `generate_custom_voice_streaming()` with CUDA graph capture — MPS incompatible

**Research findings:**
- `mlx-audio` (7.8k stars, MIT) is the mature MLX audio library. Has Qwen3-TTS CustomVoice support via `mlx-community/Qwen3-TTS-12Hz-0.6B-CustomVoice-8bit`. Streaming capable.
- PyTorch MPS can run Qwen3-TTS with `device_map="mps"` + `dtype=torch.float32` + `attn_implementation="sdpa"` — but no CUDA graph streaming.
- `mlx-audio` models use 2-3GB RAM (vs 10+GB for PyTorch). Better for 8GB Macs.

## Solution

Add `mlx-audio` as an alternative TTS backend, selected at runtime based on device. Keep `faster-qwen3-tts` for CUDA systems. The Protocol seam already exists (`TTSEngine` in `core/protocols.py`).

## Design Principles (codebase-design)

**Module:** `MLXTextToSpeech` — new adapter at existing `TTSEngine` seam.
**Interface:** Same as `TextToSpeech`: `__init__(config)`, `synthesize_stream(text, chunk_size)`, `close()`.
**Seam:** `core/protocols.py:TTSEngine` — already defined. Both backends satisfy it.
**Adapter:** `MLXTextToSpeech` adapts `mlx_audio` to `TTSEngine`. `TextToSpeech` adapts `faster_qwen3_tts` to `TTSEngine`.
**Depth:** One method (`synthesize_stream`) hides all MLX model loading, generation, chunking. Caller learns nothing about MLX.

**Dependency category:** True external (mock) — `mlx_audio` is third-party. Tests mock the `TTSEngine` protocol.

## Ticket Graph

```
T1: Fix device detection ──┐
                           ├── T3: Create MLXTTS adapter ──┐
T2: Add TTSConfig.backend ─┘                               ├── T5: Wire into build_pipeline
                                                           │
T4: Add mlx-audio dependency ──────────────────────────────┘
                                                           │
                                                   T6: Tests ┘
```

**Blocking relationships:**
- T1 and T2 are independent (parallel)
- T3 blocked by T1 + T2 (needs device detection + config field)
- T4 independent (can parallel with T1/T2/T3)
- T5 blocked by T3 + T4 (needs adapter class + dependency installed)
- T6 blocked by T5 (needs wiring done to test)

## Tickets

### T1: Fix device detection
**File:** `app/config.py:123`
**Change:** Add MPS check to `get_device()`.
**Acceptance:** `get_device()` returns `"mps"` when `torch.backends.mps.is_available()` is True.

### T2: Add TTSConfig.backend field
**File:** `app/config.py:80`
**Change:** Add `backend: str = "auto"` to `TTSConfig`. Values: `"auto"`, `"mlx"`, `"cuda"`.
**Acceptance:** Config is frozen, backward-compatible (default `"auto"`).

### T3: Create MLXTextToSpeech adapter
**File:** `app/core/tts_mlx.py` (new)
**Change:** Implement `TTSEngine` Protocol using `mlx_audio`. Load `mlx-community/Qwen3-TTS-12Hz-0.6B-CustomVoice-8bit`. Implement `synthesize_stream` via `model.generate_custom_voice()`. Use `queue.Queue` + `asyncio` bridge like current CUDA version.
**Acceptance:** Class satisfies `runtime_checkable` `TTSEngine` Protocol. Returns 24kHz float32 PCM bytes.

### T4: Add mlx-audio dependency
**File:** `pyproject.toml`
**Change:** Add `mlx-audio` as conditional dependency: `mlx-audio = {version = ">=0.1", markers = "sys_platform == 'darwin'"}`.
**Acceptance:** `pip install` on macOS installs `mlx-audio`. On Linux/CUDA, skipped.

### T5: Wire into build_pipeline
**File:** `app/pipeline.py:368`
**Change:** In `build_pipeline`, check `config.tts.backend` or `get_device()`. If `"mps"`, import `MLXTextToSpeech`. Else import `TextToSpeech`.
**Acceptance:** On MPS device, pipeline uses MLX backend. On CUDA, uses CUDA backend. No change to non-MPS behavior.

### T6: Add MLX TTS unit test
**File:** `tests/test_tts_mlx.py` (new)
**Change:** Mock `mlx_audio` imports. Test that `MLXTextToSpeech` satisfies Protocol. Test `synthesize_stream` yields bytes. Test `close` is safe to call.
**Acceptance:** Tests pass without GPU/MLX hardware (mocked).

## Acceptance Criteria (spec-level)

1. `python -m app` starts on Apple Silicon without crash
2. TTS produces 24kHz float32 PCM audio on MPS
3. `get_device()` returns `"mps"` on Apple Silicon
4. `get_device()` returns `"cuda"` on NVIDIA GPU (no regression)
5. `get_device()` returns `"cpu"` on systems with neither
6. All existing tests pass (no regression)
7. New MLX tests pass with mocked imports
8. `pyproject.toml` installs cleanly on all platforms

## Out of Scope

- Voice cloning / voice design (CustomVoice only)
- REST API adapter (`mlx-tts-server`)
- OmniVoice or other TTS models
- Streaming optimization for MLX (batch first, optimize later)
- STT MPS acceleration (faster-whisper already handles this)
