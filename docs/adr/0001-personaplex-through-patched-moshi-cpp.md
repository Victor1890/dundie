---
status: accepted, moshi.cpp superseded by ADR 0004
---

# Replace the voice pipeline with PersonaPlex through a patched moshi.cpp

Dundie replaces the VAD, STT, LLM and TTS cascade with PersonaPlex 7B (q4_k), a local full-duplex speech-to-speech model.
It runs on a 6 GB GPU through moshi.cpp with two local patches, behind our own model server.
We accept weaker spoken correction and about 60 seconds of model memory in exchange for natural, interruptible speech on local hardware.

## Considered Options

- Keep the cascade: stays on `main` as the fallback.
- AmphionLive 1.7B: needs 13 to 15 GB of GPU memory.
- Cloud GPU: excluded for now.
- A moshi.cpp fork: a second repository to maintain, so the patches are vendored against pinned commits.

## Consequences

- The model gives no learner transcript, so Whisper runs on CPU.
- Grammar Lab is deferred.
- Without the prompt-pinning patch, output turns to gibberish once the context fills.
- Without the user-audio patch, the model barely hears the learner.
- Linux with NVIDIA is the supported setup.
- Windows is not in this release; it was borderline on 6 GB and never run.
- Mac is not in this release; it stays on the old pipeline on `main`.

Decisions and measurements: https://github.com/Victor1890/dundie/issues/13
