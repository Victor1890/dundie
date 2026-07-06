# Dundie Voice Assistant Backend — Open-Source Readiness Roadmap

This is an architecture-first checklist to take the project from "working prototype" to
"publishable, maintainable open-source project." Items are grouped by theme and roughly
ordered by priority within each group. Check items off as you go.

---

## 1. Project Structure & Packaging

- [ ] **Adopt `src/` layout** — move `main.py`, `session.py`, `engine/`, `config.py` under
      `src/dundie_voice/` (or your package name). Prevents accidental imports of the
      un-installed package and is the current Python packaging convention.
- [ ] **Add `pyproject.toml`** as the single source of build/dependency/tooling config
      (PEP 517/518/621). Retire any `requirements.txt` in favor of `[project.dependencies]`
      and `[project.optional-dependencies]` (e.g. `dev`, `docs`).
- [ ] **Pin dependency ranges, not exact versions**, for a library-like project (e.g.
      `torch>=2.5,<3.0`) unless you specifically need reproducible pinning — if so, ship
      a `uv.lock` / `poetry.lock` alongside loose `pyproject.toml` ranges.
- [ ] ~~Split CUDA vs CPU/Apple Silicon dependencies into extras~~ — **superseded**:
      `qwen-tts` is being dropped; `faster-qwen3-tts` becomes the single TTS backend.
      No extras split needed for TTS specifically. See note in section 2 on
      confirming/pinning Apple Silicon (MPS) support before relying on it.
- [ ] **Add `__main__.py`** (already flagged as missing) so the package is runnable via
      `python -m dundie_voice`.
- [ ] **Add `models.py` (or `schemas.py`)** — centralize the WebSocket message shapes
      (`partial_transcription`, `full_response`, `error`, etc.) as Pydantic models instead
      of hand-built dicts. Gives you validation, docs, and versioning for free.
- [ ] **Choose and declare a versioning scheme** (SemVer) and add a `__version__` in the
      package `__init__.py`, sourced from `pyproject.toml` via `importlib.metadata`.
- [ ] **Add a `CHANGELOG.md`** (Keep a Changelog format) starting from v0.1.0.

## 2. Architecture / Core Fixes (blockers for public use)

- [ ] **Per-connection `SessionHandler`** — fix the shared-instance bug; each WebSocket
      gets its own handler, stored in the existing (currently unused) `_handlers` dict,
      keyed by `session_id`, and cleaned up on disconnect.
- [ ] **Formalize a `SessionManager` class** — owns the `_handlers` dict, handles
      creation, lookup, idle-timeout eviction, and graceful teardown. Keeps `main.py` thin.
- [ ] **Define explicit engine interfaces (Protocols/ABCs)** for VAD, STT, LLM, TTS
      (`VADEngine`, `STTEngine`, `LLMEngine`, `TTSEngine`). Both VAD and TTS are
      consolidating to single backends (Silero, `faster-qwen3-tts`), so these interfaces
      are now forward-looking rather than reconciling existing duplication — still worth
      defining, since it's what makes adding a future backend (e.g. WebRTC VAD, Deepgram
      STT, ElevenLabs TTS) a clean drop-in instead of a rewrite.
- [ ] **Simplify `engine/vad.py` away** — remove the RMS VAD implementation and
      `RMSVADConfig` entirely; Silero becomes the single VAD engine. Drop any
      RMS-specific test file (`test_vad_compare.py` benchmark becomes obsolete, or
      repurpose it as a Silero regression baseline instead of a comparison).
- [ ] **Simplify `engine/tts.py` to a single backend** — remove the `FasterQwen3TTS` /
      `Qwen3TTS` branch entirely; drop `qwen-tts` and any dependency (e.g. `librosa`) that
      existed only to support it. One less code path, one less thing to test.
- [ ] **Pin `faster-qwen3-tts` to a release that includes MPS support** — Apple Silicon
      (MPS) support is currently in an **open, unmerged PR** upstream
      (andimarafioti/faster-qwen3-tts#119), still under discussion (the maintainer is
      weighing `mlx-audio` as a possibly-faster alternative for Mac). Do not assume
      Apple Silicon works until that PR (or an equivalent) merges and ships in a release.
      Track it, and:
      - Pin `faster-qwen3-tts` to an exact version/commit once you adopt MPS support,
        rather than a loose `>=` range, since this is pre-merge functionality.
      - Document in the README exactly which platforms are verified working (CUDA
        confirmed; Apple Silicon "experimental / pending upstream PR", CPU-only TBD).
      - Revisit this item once #119 merges — re-test on real Apple Silicon hardware
        before advertising support publicly.
- [ ] **Extract a `Pipeline` orchestrator** out of `SessionHandler` — the VAD→STT→LLM→TTS
      wiring is currently coordination logic mixed with connection/session concerns.
      Separating "pipeline" from "session/transport" makes both easier to test in
      isolation and reusable outside a WebSocket context (e.g. batch/offline mode, CLI).
- [ ] **Dependency injection for engines** — construct engines from `AppConfig` in one
      composition root (e.g. a `build_pipeline(config)` factory) rather than each module
      reaching into config directly. Makes swapping implementations and mocking in tests
      much easier.
- [ ] **Hallucination filter** (`engine/filters.py`, planned but never built) — implement
      basic heuristics (repetition detection, confidence thresholding, known Whisper
      artifact phrases on silence) before STT output reaches the LLM.
- [ ] **Structured error taxonomy** — define an `ErrorCode` enum and have every failure
      path (LLM timeout, STT failure, TTS failure) emit a typed `{"type": "error", "code":
      ..., "message": ..., "retryable": bool}` instead of ad hoc strings.
- [ ] **Backpressure signaling** — when the semaphore drops chunks, send the client an
      explicit `{"type": "overloaded"}` event instead of only logging server-side.
- [ ] **Graceful shutdown** — `lifespan` should await draining/cancelling all active
      `SessionHandler` tasks and notify connected clients before the process exits.
- [ ] **Reconnection support** — allow a client to resume a session (short grace window
      keyed by `session_id`) instead of losing all state on any WS drop.

## 3. Code Quality & Consistency

- [ ] **Replace all `print()` with `logging`** (`session.py`) — configure one logger per
      module (`logger = logging.getLogger(__name__)`), consistent format, level via env var.
- [ ] **Remove duplicate `EchoCancellerConfig`** — keep the one in `config.py`, import it
      in `echo_canceller.py`.
- [ ] **Full type hints everywhere**, no bare `object` (`tts.py`) — run `mypy --strict` in
      CI and fix incrementally; add `py.typed` marker file once clean.
- [ ] **Adopt `ruff`** for linting + formatting (replaces flake8/isort/black in one tool) —
      fast, single config in `pyproject.toml`.
- [ ] **Set up `pre-commit`** with hooks for ruff, mypy, trailing whitespace, and
      conventional-commit message linting (`commitizen` or `pre-commit-hooks`).
- [ ] **Docstrings on all public classes/functions** (Google or NumPy style — pick one and
      note it in `CONTRIBUTING.md`) so `pdoc`/`mkdocstrings` can generate API docs later.
- [ ] **Remove dead/inconsistent None-checks** (`session.py:96-106`) — either make the
      attribute genuinely optional and check consistently, or remove the check.

## 4. Testing & CI

- [ ] **Add unit tests with mocked engines** — current tests hit real models
      (`test_llm.py` requires a running server); add a fast unit-test tier using fakes/
      mocks for VAD/STT/LLM/TTS so CI doesn't need GPUs or live servers.
- [ ] **Keep a separate `integration`/`e2e` marker** (`pytest.mark.integration`) for the
      real-model tests (`test_pipeline.py`, `test_full_pipeline.py`) — run these
      nightly/manually, not on every PR.
- [ ] **Add WebSocket protocol tests** using `fastapi.testclient` / `httpx` async client —
      verify message shapes match the documented protocol table exactly (this is also
      where Pydantic models from item 1 pay off).
- [ ] **Add multi-session isolation test** — the regression test that would have caught
      the shared-handler bug: two concurrent fake connections, assert no state leaks.
- [ ] **Set up GitHub Actions CI**: matrix over Python 3.10/3.11/3.12, run ruff, mypy,
      unit tests, and coverage upload (Codecov). Keep GPU/model-download tests out of the
      default matrix — most public CI runners are CPU-only.
- [ ] **Add `pytest-cov`** with a minimum coverage gate (start realistic, e.g. 60%, ratchet
      up over time).
- [ ] **Add Dependabot / Renovate config** for automated dependency PRs.

## 5. Security & Production Readiness

- [ ] **Add authentication to the WebSocket endpoint** (bearer token / signed session
      token) — currently open to anyone.
- [ ] **Lock down CORS** — replace `allow_origins=["*"]` with an env-configurable
      allowlist, wildcard only as an explicit opt-in for local dev.
- [ ] **Add rate limiting** (e.g. `slowapi` or a simple token bucket per IP/session) in
      front of the WS endpoint.
- [ ] **Add a `SECURITY.md`** describing how to report vulnerabilities responsibly — a
      baseline expectation for any public repo, especially one accepting untrusted audio
      input and calling out to an LLM.
- [ ] **Input validation on audio frames** — enforce max frame size / duration server-side
      to prevent memory-exhaustion abuse via oversized binary payloads.
- [ ] **Secrets hygiene** — confirm no API keys/base URLs with credentials are hardcoded
      anywhere in config defaults or tests; document required env vars in `.env.example`.

## 6. Observability

- [ ] **Per-turn latency tracing** — attach `vad_ms`, `stt_ms`, `ttft_ms`, `tts_ttfa_ms` to
      the `full_response` message and to structured logs, so the latency table in the
      README is verifiable rather than aspirational.
- [ ] **Implement the missing `/stats` endpoint** — active sessions, rolling average
      per-stage latency, error rate. Even a minimal in-memory version is useful.
- [ ] **Structured logging** (JSON logs via `structlog` or stdlib `logging` with a JSON
      formatter) so logs are machine-parseable once someone runs this in a real deployment.
- [ ] **Optional OpenTelemetry hooks** — not required day one, but stubbing trace spans
      around each pipeline stage now makes it a drop-in later.

## 7. Documentation

- [ ] **README overhaul**: badges (CI status, license, Python version), architecture
      diagram (the one in this doc is a great start), quickstart, and a clear "supported
      platforms" section (CUDA vs Apple Silicon vs CPU-only, and what degrades where).
- [ ] **`docs/` folder or MkDocs site** — architecture doc, protocol reference (the
      WebSocket message table), and a "how to add a new engine backend" guide (this is
      where the Protocol/ABC work in section 2 becomes a real onboarding asset).
- [ ] **API reference generation** — `mkdocstrings` or `pdoc` off your docstrings once
      type hints/docstrings are consistent.
- [ ] **`CONTRIBUTING.md`** — dev setup, how to run tests (unit vs integration), coding
      style, PR process, commit conventions.
- [ ] **`CODE_OF_CONDUCT.md`** — use the Contributor Covenant template.
- [ ] **Fix the docs/code mismatch** — README currently documents `/stats`, which doesn't
      exist; audit all documented behavior against actual code before publishing.
- [ ] **Add architecture decision records (ADRs)** for non-obvious choices (why Silero
      over RMS/WebRTC VAD, why `faster-qwen3-tts` as the sole TTS backend, why 24kHz,
      etc.) — `docs/adr/0001-...md`. Very valuable for future contributors who'll
      otherwise ask "why not just use X," and a natural place to record *why* the RMS
      and `qwen-tts` paths were removed (not just that they were).

## 8. Open-Source Repo Hygiene

- [ ] **Choose and add a `LICENSE`** (MIT/Apache-2.0 are the common defaults for this kind
      of project) — required before anyone can legally use/contribute to it.
- [ ] **GitHub issue templates** (bug report, feature request) and a PR template.
- [ ] **`.github/FUNDING.yml`** if relevant, and repo topics/description for discoverability.
- [ ] **Semantic release automation** (optional) — `python-semantic-release` or manual
      tagging tied to the CHANGELOG.
- [ ] **Decide on a governance note** — even a one-paragraph "maintained by X, PRs welcome,
      response time expectations" sets contributor expectations.

## 9. Performance / Nice-to-haves (post-launch)

- [ ] **Model warm-up at startup**, not lazy-on-first-request, to avoid first-user latency
      spike (verify current behavior first).
- [ ] **Per-session device override** (e.g. force a session onto CPU/MPS vs. CUDA once
      `faster-qwen3-tts`'s device auto-detection is in place) for future tiering.
- [ ] **Auto language detection** for STT if `STTConfig.language` is currently pinned.
- [ ] **Persona registry** — generalize the current single system-prompt-from-file
      pattern (`prompts/teachers/emma.txt`) into a small pluggable persona system
      (prompt + speaker + params), since it's already 80% there.

---

## Suggested sequencing

1. **Correctness & security blockers** (section 2's first 3 items, section 5) — these are
   what make the project *safe* to let strangers run.
2. **Structure/packaging** (section 1) + **code quality tooling** (section 3) — this is
   what makes it *look and feel* like a real open-source project on first impression.
3. **Tests + CI** (section 4) — protects you once external PRs start arriving.
4. **Docs + repo hygiene** (sections 7–8) — what actually gets you contributors and stars.
5. **Observability + performance polish** (sections 6, 9) — ongoing, not blocking launch.