# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2025-07-06

### Added

- Real-time voice assistant pipeline: VAD → STT → LLM → TTS over WebSocket
- Dual VAD engines: Silero (neural) and RMS (lightweight), selectable at config
- Faster-Whisper STT with GPU acceleration and partial transcription
- Qwen3-TTS with dual backends: FasterQwen3TTS (CUDA) and Qwen3TTS (CPU/Apple Silicon)
- OpenAI-compatible LLM client with streaming support
- Echo cancellation via RMS correlation with TTS reference buffer
- Barge-in support: interrupt assistant mid-response by speaking
- Conversation memory with turn history for contextual LLM responses
- Frozen dataclass configuration with auto device detection
- WebSocket protocol with binary audio and JSON responses
- Health check endpoint at `/health`
- `src/` layout with `python -m app` entry point
- Pydantic models for WebSocket message schemas
