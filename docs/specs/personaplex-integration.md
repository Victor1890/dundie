# PersonaPlex integration spec

Replace the VAD, STT, LLM and TTS pipeline on `staging` with PersonaPlex 7B (q4_k, moshi.cpp).
`main` keeps the old pipeline as the fallback. There is no runtime switch.

- Map and decisions: https://github.com/Victor1890/dundie/issues/13
- Terms: `GLOSSARY.md`
- Why: `docs/adr/0001-personaplex-through-patched-moshi-cpp.md`
- Items marked **(assembly)** fill a gap between decisions. Each ticket number names the source.

## 1. Scope

| In | Out |
|---|---|
| Linux with NVIDIA, 6 GB GPU | Windows |
| Apple Silicon Mac, through the MLX model server (ADR 0003, proposed) | |
| Full-duplex call with Eimy | Grammar Lab engine |
| Learner transcript and saved history | Cloud GPU |
| Call limits and microphone warnings | Mic test screen, temperature guard |

## 2. Parts

| Part | Location | Job |
|---|---|---|
| Patches | `backend/duplex/patches/` | two moshi.cpp fixes |
| Model server | `backend/duplex/server/` | C++ tool, holds the model, localhost TCP |
| Relay | `backend/app/` | browser WebSocket to model server |
| Transcript | `backend/app/` | faster-whisper on CPU |
| Scripts | `backend/scripts/setup-duplex.sh`, `run-duplex.sh` | build and start |
| Client | `frontend/src/modules/voice-avatar/` | new messages and warnings |

## 3. Build and setup (#19)

- `setup-duplex.sh` clones into `backend/duplex/.cache/dundie-duplex/` (git-ignored). Each worktree gets its own copy; set `DUPLEX_HOME` to share one.
- Pins: moshi.cpp `f1fabbd`, ggml `8cf09e9c` (branch `for_moshi`), SentencePiece `v0.2.0`.
- It applies both patches, then builds moshi.cpp with CUDA, then builds the model server.
- Patch 1 keeps the voice and persona prompt when the context wraps (#18, resolution comment).
- Patch 2 stops the model overwriting the learner's audio (#22, patch in the first comment).
- It downloads model files at pinned revisions and verifies checksums:

| Hugging Face repo | Revision prefix used in tests |
|---|---|
| `Codes4Fun/personaplex-7b-v1-q4_k-GGUF` | `1685c702` |
| `Codes4Fun/moshi-common` | `a39d6430` |

- It prints the NVIDIA Open Model License notice and link before downloading.
- Weights are never redistributed.
- `setup-duplex.sh` reads an optional `HF_TOKEN` on both platforms and sends it through `hf_curl` on curl stdin. It is required only for the gated repo on macOS.
- Both scripts fail early with a clear message when `nvcc`, `cmake` or a 6 GB NVIDIA GPU is missing.
- On macOS (Apple Silicon) `setup-duplex.sh` instead builds a Python 3.12 venv with the pinned personaplex-mlx (`backend/duplex/mlx/`, patches in `backend/duplex/mlx/patches/`) and downloads about 17 GB of weights from the ungated mirror `kp-forks/personaplex-7b-v1`. For the gated official `nvidia/personaplex-7b-v1`, set `PERSONAPLEX_WEIGHTS_REPO` to it and export `HF_TOKEN`. Every file is checked against a pinned sha256. `run-duplex.sh` starts `backend/duplex/mlx/server.py` on the same TCP protocol.
- Without a local model server, set `DUPLEX_HOST` to a Linux NVIDIA box that runs one.
- `backend/scripts/setup.sh` stops installing PyTorch, TorchAudio, Transformers, ONNX Runtime and old TTS and STT packages.
- `backend/scripts/setup.sh` installs FastAPI, `faster-whisper`, NumPy and the rest.

## 4. Model server (#17)

- Loads the model once. Runs one conversation at a time.
- FastAPI is its client. FastAPI does not start it.
- `run-duplex.sh` starts it.

Wire format: 1 byte type, 4 bytes length, payload.

| Direction | Types |
|---|---|
| FastAPI to server | `start` (JSON: voice, persona prompt), `audio`, `end` |
| Server to FastAPI | `ready`, `audio`, `text`, `busy`, `error` |

## 5. Relay (#17)

- Browser input stays float32, 24 kHz, 4096-sample chunks.
- The relay re-slices input into 1920-sample frames (80 ms) on an 80 ms clock.
- It sends silence when no microphone frame is ready.
- Input buffer holds about 400 ms. Older audio drops and the browser gets `overloaded`.
- Output frames pass to the browser unchanged. No resampling.
- The relay connects to a configured address and retries.
- `/health` reports model server status, without importing PyTorch **(assembly)**.
- A second call gets `error` "busy".
- Disconnect ends the conversation. There is no resume pool. Reconnect starts fresh.
- The backend keeps no data. `POST /sessions` is removed (ADR 0002).
- `session_ready` is sent only when the model is ready (about 5 to 6 s).

Persona and voice:

- Prompt file `prompts/teachers/eimy-duplex.txt`, chosen by environment variable. Voice `VARF0`.
- Prompt text (#15):

```
You are Eimy, an English teacher for adult learners. Chat about the student's day. When the student makes a grammar mistake, repeat the sentence correctly, then ask a follow-up question. Keep answers short.
```

### Browser messages

| Message | When | Source |
|---|---|---|
| `session_ready` | model ready | #17 |
| `assistant_text` | each streamed word | #17 |
| `speaking` (true or false) | from output loudness | #17 |
| `full_response` | Eimy's utterance ends (1 s without text) | #17 |
| `full_transcription` | learner transcript ready | #16 |
| `overloaded`, `error` | as today | #17 |
| `grammar_insight` | kept, never sent while Grammar Lab is off | #16, #17 |
| `call_warning` `{reason, seconds_left}` | 1 minute before an ending | **(assembly)**, #24 |
| `call_warning_cleared` | learner speaks during a silence warning | **(assembly)**, #24 |
| `call_ended` `{reason}` | relay ends the call | **(assembly)**, #24 |

- `reason` is `time_limit` or `silence` **(assembly)**.
- Removed: `chunk_response`, `partial_transcription`, `interrupted`.

### History

- On Eimy's utterance end, save one `assistant` message with empty `latency_ms`.
- On each transcript, save one `user` message.
- Stamp the `user` message with the time the learner's utterance started **(assembly)**.

## 6. Transcript (#16)

- faster-whisper `small.en`, int8, 4 CPU threads, inside FastAPI.
- Utterance starts when microphone volume passes a threshold.
- It ends after 700 ms of quiet, or at 20 s.
- One transcription runs and one waits. Older ones drop silently.
- Transcription never slows the call.
- No live partial text. Words appear 1 to 2 s after the learner stops.

## 7. Call limits (#24)

- A call ends after 15 minutes by default, set by environment variable.
- A call ends after 3 minutes without learner speech.
- The silence timer starts at `session_ready` **(assembly)**.
- Eimy's speech does not reset the silence timer.
- Learner speech is detected as in section 6.
- A new call is allowed immediately.

## 8. Client

- Handle the messages in section 5 (`pages/index.tsx`, `useConversationActivity.ts`).
- Show a connecting state until `session_ready`.
- Keep `echoCancellation` on for microphone capture (#20).
- Grammar Lab panel stays in the repo, disabled.
- Call warnings: show on screen 1 minute before an ending, then show the reason after it.

Microphone warnings (#25), detected in the browser only, never ending a call:

| Condition | Text | Clears |
|---|---|---|
| No learner speech in the first 20 s after `session_ready` | "We cannot hear you. Check that your microphone is not muted and is the right one." | first learner speech |
| 1% of samples at full scale within 3 s (starting value) | "Your microphone is too loud. Lower the input volume in system settings." | a few seconds of clean signal |

## 9. Removal (#16, #17, #19)

Delete on `staging`:

- `pipeline.py`, VAD, STT, both TTS backends, echo canceller, hallucination filter.
- Their config, tests and demo scripts.
- `backend/setup_windows.bat` and `backend/specs/apple-silicon-tts.md` **(assembly)**.
- PyTorch use in the session router and `config.py`.

Keep: `core/llm.py`, `core/grammar.py`, with `grammar.enabled` false by default.

Update `README.md`, `backend/README.md` and `backend/AGENTS.md` to match **(assembly)**.

## 10. Suggested build order (assembly)

1. Setup script, patches and model server.
2. Relay audio path, with tests against a fake model server.
3. Connecting state, busy, overload and health.
4. Eimy's words, then the learner transcript and history.
5. Call limits and microphone warnings.
6. Removal of the old pipeline, then the live acceptance run.

A card over 400 changed lines goes to human merge.

## 11. Acceptance criteria

- [ ] On a clean Linux NVIDIA machine, `setup-duplex.sh` builds and `run-duplex.sh` starts the server.
- [ ] A missing GPU, `nvcc` or `cmake` gives a clear message and a non-zero exit.
- [ ] Relay tests pass against a fake model server: framing, busy, overload, disconnect.
- [ ] A live call: Eimy hears the learner, answers, and stops when interrupted, through the browser.
- [ ] A 15-minute call stays coherent; record frames per second and peak GPU temperature.
- [ ] Time and silence limits each warn 1 minute early and end the call with a reason.
- [ ] With microphone boost turned up, the saturation warning appears.
- [ ] A muted microphone shows the "cannot hear you" warning after 20 s.
- [ ] Learner and Eimy messages appear in saved history.
- [ ] Backend and frontend checks in `AGENTS.md` pass.

## 12. Known limits and risks

- The model remembers about 60 seconds.
- Spoken grammar correction is rare.
- Whisper can silently correct learner grammar in the transcript.
- The longest coherence test so far is about 5 minutes.
- One scripted run aborted (exit -6) and did not reproduce in 12 runs (#22).
- GPU reached 83 °C in tests.
- Browser echo cancellation is not yet tested end to end.
- Continuous output can let browser playback delay grow; check it in the 15-minute test.
