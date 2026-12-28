# PersonaPlex integration spec

How a call with PersonaPlex 7B (q4_k) behaves. It replaced the old VAD, STT, LLM and TTS pipeline.
The code cites sections 3 to 7 by number. Do not renumber them.

- Map and decisions: https://github.com/Victor1890/dundie/issues/13
- Terms: `GLOSSARY.md`
- Why: `docs/adr/0001-personaplex-through-patched-moshi-cpp.md`, `docs/adr/0004-rust-model-server-on-linux.md`
- Items marked **(assembly)** fill a gap between decisions. Each ticket number names the source.

## 1. Scope

| In | Out |
|---|---|
| Linux with NVIDIA, 6 GB GPU | Windows |
| Apple Silicon Mac, with Metal | |
| Full-duplex call with Eimy | Grammar Lab engine |
| Learner transcript, on screen only | Cloud GPU |
| Call limits and microphone warnings | Mic test screen, temperature guard |

## 2. Parts

| Part | Location | Job |
|---|---|---|
| Model server | `server-duplex/` | Rust program, holds the model, localhost TCP, own scripts |
| Relay | `backend/app/` | browser WebSocket to model server |
| Transcript | `backend/app/` | faster-whisper on CPU |
| Scripts | `server-duplex/scripts/setup.sh`, `start.sh` | build and start |
| Client | `frontend/src/modules/voice-avatar/` | microphone, playback, call screen, warnings |

## 3. Build and setup (#19)

- `setup.sh` builds `server-duplex/` with Cargo: CUDA on Linux, Metal on macOS. `Cargo.lock` pins every dependency.
- Models go to `.cache/` in the server's folder (git-ignored). Each worktree gets its own copy; set `DUPLEX_HOME` to share one.
- The server keeps the voice and persona prompt when the context wraps (#18, resolution comment).
- It also moves them forward every 40 s, because the model breaks down once they are about 4,000 frames away.
- It never overwrites the learner's audio (#22).
- It downloads model files at pinned revisions and verifies checksums:

| Hugging Face repo | Revision prefix used in tests |
|---|---|
| `Codes4Fun/personaplex-7b-v1-q4_k-GGUF` | `1685c702` |
| `Codes4Fun/moshi-common` | `a39d6430` |
| `kyutai/mimi` (audio codec) | `89091b3e` |

- It prints the NVIDIA Open Model License notice and link before downloading.
- Weights are never redistributed.
- `setup.sh` reads an optional `HF_TOKEN` on both platforms and sends it through `hf_curl` on curl stdin. It is never required: both platforms download from ungated repos.
- Setup fails early with a clear message when `cargo` is missing, and on Linux when `nvcc` or a 6 GB NVIDIA GPU is.
- Without a local model server, set `DUPLEX_HOST` to a Linux NVIDIA box that runs one.
- The backend installs no PyTorch, TorchAudio, Transformers or ONNX Runtime.

## 4. Model server (#17)

- Loads the model once. Runs one conversation at a time.
- FastAPI is its client. FastAPI does not start it.
- `start.sh` starts it.

Wire format, models and speed: `server-duplex/README.md`.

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
- The backend keeps no data (ADR 0002).
- `session_ready` is sent only when the model is ready (a few seconds).

Persona and voice:

- Prompt file `prompts/teachers/eimy-duplex.txt`, chosen by environment variable. Voice `VARF0`.
- Prompt text, copied from that file. The model server wraps it in `<system>` tags:

```
You are a wise and friendly teacher. Your name is Eimy and you teach English.
You enjoy having a good conversation. You are talking with Victor, a software developer who is learning English.
Have a casual conversation about whether AI will change how people work. You are curious, share your own opinions, and ask short questions.
When Victor makes a grammar mistake, you say the sentence correctly and continue the conversation.
```

### Browser messages

| Message | When | Source |
|---|---|---|
| `session_ready` | model ready | #17 |
| `assistant_text` | each streamed piece of a word; a leading space starts a new word | #17 |
| `speaking` (true or false) | from output loudness | #17 |
| `full_response` | Eimy's utterance ends (1 s without text) | #17 |
| `full_transcription` | learner transcript ready | #16 |
| `overloaded` | the relay dropped learner audio | #17 |
| `error` | busy, or the model server failed | #17 |
| `call_warning` `{reason, seconds_left}` | 1 minute before an ending | **(assembly)**, #24 |
| `call_warning_cleared` | learner speaks during a silence warning | **(assembly)**, #24 |
| `call_ended` `{reason}` | relay ends the call | **(assembly)**, #24 |

- `reason` is `time_limit` or `silence` **(assembly)**.
- Never sent: `grammar_insight`. The client still accepts it, but the backend has no Grammar Lab.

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

- Handles the messages in section 5 (`engine/messages.ts`).
- Open the microphone before the socket, so an unanswered permission prompt does not hold the one call.
- Stay on the start screen, with a connecting state and Cancel, until `session_ready`. A call that cannot start says why there.
- Ask the learner to say hello until someone has spoken. Nothing tells Eimy to speak first.
- Keep `echoCancellation` on for microphone capture (#20).
- Restart audio that the system paused. If that needs a tap, say "The sound is paused".
- When the microphone is lost, go on with the next one. With none left, end the call and say why.
- Keep the screen on during a call. Ask before a live call is closed or reloaded.
- The Grammar Lab tab stays, and stays empty.
- Call warnings: count down on screen from 1 minute before an ending, then show the reason after it.
- One notice at a time: a call warning first, then the microphone warning, then overload.

Microphone warnings (#25), detected in the browser only, never ending a call:

| Condition | Text | Clears |
|---|---|---|
| No learner speech in the first 20 s after `session_ready` | "We cannot hear you. Check that your microphone is not muted and is the right one." | first learner speech |
| 1% of samples at full scale within 3 s (starting value) | "Your microphone is too loud. Lower the input volume in system settings." | a few seconds of clean signal |

## 9. Acceptance criteria

- [ ] On a clean Linux NVIDIA machine, `setup.sh` builds and `start.sh` starts the server.
- [ ] A missing GPU, `nvcc` or `cargo` gives a clear message and a non-zero exit.
- [ ] Relay tests pass against a fake model server: framing, busy, overload, disconnect.
- [ ] A live call: Eimy hears the learner, answers, and stops when interrupted, through the browser.
- [ ] A 15-minute call stays coherent; record frames per second and peak GPU temperature.
- [ ] Time and silence limits each warn 1 minute early and end the call with a reason.
- [ ] With microphone boost turned up, the saturation warning appears.
- [ ] A muted microphone shows the "cannot hear you" warning after 20 s.
- [ ] Backend and frontend checks in `AGENTS.md` pass.

## 10. Known limits and risks

- The model remembers about 60 seconds.
- Spoken grammar correction is rare.
- Whisper can silently correct learner grammar in the transcript.
- The longest coherence test so far is 7.5 minutes, on Linux with recorded speech.
- GPU reached 89 °C in tests.
- Browser echo cancellation is not yet tested end to end.
- Continuous output can let browser playback delay grow; check it in the 15-minute test.
