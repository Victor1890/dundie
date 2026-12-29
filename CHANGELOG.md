# Changelog

All notable changes to Dundie, newest first. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versions stay below 1.0.0 while Dundie is a prototype.

Versions up to 0.8.0 were rebuilt from the git history.

## Unreleased

## 0.8.0 - 2026-12-29

Run Dundie with Docker.

### Added

- Run all three programs with Docker Compose, on Linux with an NVIDIA GPU ([#189](https://github.com/Victor1890/dundie/pull/189))
- Run on an Apple Silicon Mac with Docker, with the model server outside Docker on the Apple GPU ([#190](https://github.com/Victor1890/dundie/pull/190))

### Removed

- The PersonaPlex integration spec ([#190](https://github.com/Victor1890/dundie/pull/190))

## 0.7.0 - 2026-12-28

A calmer, more honest call.

### Added

- A new call screen design, and the transcript stays after the call ends ([#171](https://github.com/Victor1890/dundie/pull/171))
- A new start screen, which shows why a call could not start ([#177](https://github.com/Victor1890/dundie/pull/177))
- A dropped call reconnects as a new conversation ([#178](https://github.com/Victor1890/dundie/pull/178))
- The microphone is asked for before the call connects, and call-ending warnings count down ([#171](https://github.com/Victor1890/dundie/pull/171))
- Screen reader support, and layouts for small screens and large text ([#171](https://github.com/Victor1890/dundie/pull/171))
- Calls keep going on phones, and blocked microphones, unsupported browsers and missing pages are explained ([#171](https://github.com/Victor1890/dundie/pull/171))
- The model server prints system information, model settings and live memory use ([#169](https://github.com/Victor1890/dundie/pull/169))

### Changed

- A call no longer has a 15 minute limit; only 3 minutes of silence ends it ([#177](https://github.com/Victor1890/dundie/pull/177))
- No running clock during a call ([#178](https://github.com/Victor1890/dundie/pull/178))
- The backend is set up with `uv sync` instead of a setup script ([#173](https://github.com/Victor1890/dundie/pull/173))
- Calmer call screen and silence warning ([#179](https://github.com/Victor1890/dundie/pull/179))

### Fixed

- The call screen no longer shows states that are not true ([#171](https://github.com/Victor1890/dundie/pull/171))
- The app stays on the call screen when the server is down ([#172](https://github.com/Victor1890/dundie/pull/172))
- Audio sent while the model loads no longer arrives late ([#173](https://github.com/Victor1890/dundie/pull/173))
- A cancelled call can be retried at once ([#174](https://github.com/Victor1890/dundie/pull/174))

### Removed

- Unused code and packages in all three programs ([#173](https://github.com/Victor1890/dundie/pull/173), [#175](https://github.com/Victor1890/dundie/pull/175), [#178](https://github.com/Victor1890/dundie/pull/178), [#179](https://github.com/Victor1890/dundie/pull/179))

## 0.6.0 - 2026-12-25

A new Rust model server for Linux and Mac.

### Added

- A model server written in Rust, for Linux (CUDA) and macOS (Metal), in `server-duplex/`

### Changed

- The model server moved out of `backend/` ([#160](https://github.com/Victor1890/dundie/pull/160), [#162](https://github.com/Victor1890/dundie/pull/162))
- A new teacher prompt for Eimy

### Fixed

- Model downloads no longer need access to gated weights ([#149](https://github.com/Victor1890/dundie/pull/149))
- The teacher prompt is kept when the model memory fills on a Mac ([#165](https://github.com/Victor1890/dundie/pull/165))
- Reply audio no longer cuts when a frame is late, and the microphone's auto gain is off ([#166](https://github.com/Victor1890/dundie/pull/166))

### Removed

- The patched C++ model server

## 0.5.0 - 2026-12-21

Meet Eimy: she hears you while she speaks.

### Added

- PersonaPlex, a model that hears and speaks at the same time ([#109](https://github.com/Victor1890/dundie/pull/109))
- The learner's words shown during the call ([#109](https://github.com/Victor1890/dundie/pull/109))
- Call limits for time and silence, and microphone warnings ([#109](https://github.com/Victor1890/dundie/pull/109))
- An animated orb that follows your voice and Eimy's ([#118](https://github.com/Victor1890/dundie/pull/118))

### Changed

- The teacher is now called Eimy instead of Emma ([#114](https://github.com/Victor1890/dundie/pull/114), [#115](https://github.com/Victor1890/dundie/pull/115))
- The backend is now a stateless relay that takes one call at a time ([#109](https://github.com/Victor1890/dundie/pull/109))

### Removed

- The separate voice detection, speech-to-text, LLM and text-to-speech steps ([#109](https://github.com/Victor1890/dundie/pull/109))
- Grammar analysis; the Grammar Lab tab is still shown, but stays empty ([#109](https://github.com/Victor1890/dundie/pull/109))
- The database, saved history and the landing page code ([#109](https://github.com/Victor1890/dundie/pull/109))
- Reconnecting a dropped call ([#109](https://github.com/Victor1890/dundie/pull/109))

## 0.4.0 - 2026-09-15

Grammar Lab arrives, and accounts go.

### Added

- Grammar Lab: grammar corrections and vocabulary suggestions during the conversation ([#12](https://github.com/Victor1890/dundie/pull/12))
- Text-to-speech with MLX on Apple Silicon ([#11](https://github.com/Victor1890/dundie/pull/11))
- Latency shown in the call

### Changed

- The orb no longer needs p5.js

### Removed

- Accounts, sign up and login
- The landing page is no longer shown; the app opens on the call screen

## 0.3.0 - 2026-08-02

A new look, from the landing page to the call.

### Added

- A new landing page ([#9](https://github.com/Victor1890/dundie/pull/9), [#10](https://github.com/Victor1890/dundie/pull/10))
- A sign up page, a "coming soon" forgot password page, and login kept in an httpOnly cookie

### Changed

- New design for colours, type, layout and the call screen ([#8](https://github.com/Victor1890/dundie/pull/8))

## 0.2.0 - 2026-07-24

Accounts arrive, and conversations are saved.

### Added

- Accounts with register, login and logout, and one session per user ([#6](https://github.com/Victor1890/dundie/pull/6), [#7](https://github.com/Victor1890/dundie/pull/7))
- Conversations saved in a database ([#6](https://github.com/Victor1890/dundie/pull/6))
- API documentation with Swagger
- Project README, MIT license and third-party notices

### Changed

- The backend is organised by feature, in `backend/app/` ([#6](https://github.com/Victor1890/dundie/pull/6))

## 0.1.0 - 2026-07-08

A sturdier pipeline that survives reconnects.

### Added

- Reconnection with a grace period ([#3](https://github.com/Victor1890/dundie/pull/3))
- A filter for speech-to-text hallucinations ([#3](https://github.com/Victor1890/dundie/pull/3))
- Structured errors, backpressure and graceful shutdown ([#3](https://github.com/Victor1890/dundie/pull/3))

### Changed

- New backend architecture ([#1](https://github.com/Victor1890/dundie/pull/1), [#2](https://github.com/Victor1890/dundie/pull/2))
- Text-to-speech uses faster-qwen3-tts only, on NVIDIA GPUs and, experimentally, Apple Silicon

### Fixed

- Two connections no longer share one session ([#2](https://github.com/Victor1890/dundie/pull/2))

### Removed

- RMS voice detection and the fallback text-to-speech engine ([#2](https://github.com/Victor1890/dundie/pull/2))

## 0.0.1 - 2026-07-05

The first voice assistant: you speak, it answers out loud.

### Added

- First version: a web client and a Python server in one repository
- Voice activity detection, Faster-Whisper speech-to-text and replies from an OpenAI-compatible LLM
- Spoken replies with Qwen3 text-to-speech
- Interrupting the assistant, echo cancellation and conversation memory
