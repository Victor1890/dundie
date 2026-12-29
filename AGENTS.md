# AGENTS.md

Dundie: a real-time voice assistant. A learner practises English by talking to Eimy, an AI teacher.

## How a call works

Three programs, started separately or together with Docker:

| Program | Port | Job |
|---|---|---|
| `frontend/` | 3000 | Browser client: microphone, playback, call screen |
| `backend/` | 4000 | FastAPI relay: audio both ways, learner transcript, silence limit. Stateless |
| `server-duplex/` | 4100 | Rust model server: runs PersonaPlex, hears and speaks at the same time |

1. The browser opens `ws://localhost:4000/ws/transcriptions` after the microphone is allowed. In Docker it uses the page's own address, and Caddy passes `/ws` on.
2. The backend connects to the model server over TCP and sends the voice and Eimy's prompt.
3. The model server loads them and answers `ready`. The browser gets `session_ready`, the call is live, and the browser starts to stream the microphone as float32 PCM, 24 kHz, mono.
4. Every 80 ms the backend sends one frame of 1,920 samples. The model server returns one frame of Eimy's audio, plus text when she says a word.
5. The backend passes audio on as binary and everything else as JSON.
6. Separately, the backend transcribes the learner on the CPU. This never slows the audio.

- One call at a time. A second one gets `busy`.
- Nothing is saved, and there is no database. A dropped call reconnects as a new conversation.
- Eimy has no separate speech-to-text, LLM or text-to-speech step. PersonaPlex does all three.

## Models

| Model | Runs in | Job |
|---|---|---|
| PersonaPlex 7B (`q4_k` GGUF) | `server-duplex/`, GPU | Eimy: listens, thinks and speaks |
| Mimi codec | `server-duplex/`, with PersonaPlex | Turns audio into tokens and back |
| faster-whisper `small.en` (int8) | `backend/`, CPU | Writes down what the learner said |

Sources, sampling values and measured speed: `server-duplex/README.md`.

## Commands

| Task | Command |
|---|---|
| Run everything in Docker (Linux, NVIDIA) | `docker compose up --build` |
| Run with Docker (macOS, Apple Silicon) | `server-duplex/scripts/start.sh`, then `docker compose -f compose.mac.yaml up --build` |
| Backend setup | `cd backend && uv sync --python 3.10` |
| Backend run (:4000) | `cd backend && uv run app` |
| Backend test | `cd backend && uv run pytest` |
| Backend lint, types | `cd backend && uv run ruff check . && uv run mypy app` |
| Model server setup | `cd server-duplex && scripts/setup.sh` |
| Model server run (:4100) | `cd server-duplex && scripts/start.sh` |
| Model server test | `cd server-duplex && cargo test --no-default-features` |
| Model server lint | `cd server-duplex && cargo clippy --no-default-features --all-targets -- -D warnings && cargo fmt --check` |
| Frontend install | `cd frontend && pnpm install` |
| Frontend run (:3000) | `cd frontend && pnpm dev` |
| Frontend test | `cd frontend && pnpm test` |
| Frontend check, build | `cd frontend && pnpm check && pnpm build` |
| Frontend e2e (local only, not in CI) | `cd frontend && pnpm e2e` |

Checks that already fail on `main`. Do not blame your change for them, and add no new ones:

- `pnpm check`: clean, except for files in `playwright-report/` after an e2e run; `pnpm exec biome check src e2e` skips those.

## Where things live

| Path | What |
|---|---|
| `compose.yaml` | all three programs in Docker; only the frontend port is published |
| `compose.mac.yaml` | backend and frontend for a Mac; extends `compose.yaml`; the model server runs outside Docker, on the Apple GPU |
| `server-duplex/Dockerfile` | model server image with CUDA, for Linux |
| `backend/app/` | relay server |
| `backend/AGENTS.md` | backend rules; READ before backend work |
| `server-duplex/` | PersonaPlex model server (Rust; CUDA on Linux, Metal on macOS, CPU without either feature) |
| `server-duplex/README.md` | model server: models, protocol, settings; READ before Rust server work |
| `frontend/src/` | browser client |
| `frontend/README.md` | client internals: call engine, WebSocket layer, state |
| `frontend/docs/architecture.md` | frontend module rules |
| `frontend/DESIGN.md` | design system; READ before UI work |
| `docs/specs/personaplex-integration.md` | call behaviour: relay, transcript, silence limit, warnings |
| `docs/adr/` | why it is built this way |
| `docs/super-board/PROJECT.md` | project overview |

## Conventions

- No monorepo tooling. Run each app from its own directory.
- Docker setup, settings and limits: `README.md`, "Run with Docker".
- The compose files publish the frontend port only. NEVER publish the backend or the model server.
- `compose.mac.yaml` takes `backend` and `frontend` from `compose.yaml`. After a change to `compose.yaml`, check both with `docker compose config`.
- Python runs through `uv run`, in containers too: `uv run app`, `uv run pytest`. NEVER `python -m app`. Activating the venv is optional. JS via `pnpm`.
- Frontend: a `className` that depends on a condition goes through `cn()` from `@/shared/utils`. NEVER a bare ternary, template literal or string concat: `className={cn(paused ? "text-muted-foreground" : "text-foreground")}`.
- Changed documented behaviour? Update its doc in the same change.

### Model server rules

- The server and `backend/app/call/relay.py` speak one TCP protocol. Change both together.
- The `duplex` health check in `compose.yaml` sends that protocol's `end` message. Keep it in step.
- Keep `Cargo.lock`, every model revision and every file sha256 pinned.
- Run all model work on the thread that loaded the model. A CUDA context belongs to one thread.
- Keep the voice and prompt close behind the call (`prompt_shift`). Too far away, the model talks nonsense.
- The scripts parse env files and never source them.
- Tests live in `tests/`, never in `src/`. Make an item `pub` when a test needs it.
- Tests need no GPU and no weights. Only the `metal` feature's test uses a GPU.
- `scripts/talk.rs` is a hand tool without tests.

<!-- super-board:begin v3.1.2 (managed; edits inside are overwritten on upgrade) -->
## Super Board

Board: Backlog · Ready · Building · QA · Review · Blocked · Done. Labels route: `qa` skips Building · `bug`, `feature`, none → built first.

| When | Use | NEVER |
|---|---|---|
| Set up / repair the board | `/super-board onboard` | DON'T hand-edit config mid-run |
| Check tickets before a run | `/super-board lint` | NEVER run with AC-less tickets |
| Drain the board | `/super-board run` | NEVER build, test or merge from the orchestrator |
| Board state / halt | `/super-board status` · `/super-board stop` | |
| Build one ticket | `/super-build` | NEVER build outside the card's worktree |
| QA a branch, or a live URL alone | `/super-qa` · `/super-qa <url>` | NEVER mark QA pass without evidence |
| Review a PR, merge | `/super-review` | NEVER `gh pr merge` direct — merge gate only |
| File bugs from Sentry, PostHog, PRs | `/super-collect` | DON'T file without a verifier pass |
| UI polish | `/ui-refine-loop` (human runs it) | board NEVER runs it |
| Diagram / explainer page | `/visual` | |
| Commit, pull, push this branch | `/git-sync` | NEVER force push or rebase shared history |

| Rule | Value |
|---|---|
| Config | `.claude/super-board/configs/<slug>.json` |
| Isolation | 1 card · 1 worktree · 1 branch |
| Merge | auto for normal changes · money, auth, destructive schema (DROP/TRUNCATE/RENAME) → human · PR > 400 changed lines → human |
| Migrations | additive → robot migrates allowed DBs only · live DB ALWAYS → 🙋 needs you |
| Blocked card | block-template comment · last line `blocked-by:` · 🙋 = needs you |
| Secrets | NEVER read `.env`; key names via `.claude/bin/super-board-env-check.sh` |

## Writing (super-board)

| Thing | Format → `.claude/skills/super-board/references/writing-standard.md` |
|---|---|
| Commit, PR title | `<emoji> [type] scope: subject` + short bullets · ✨ feat 🐛 fix 🔧 chore ♻️ refactor 🧪 test 📝 docs |
| PR body | blocks: status · Problem · Solution · AC + proof · history · Before\|After · Risk — `super-board-pr-body.sh` |
| Ticket | Problem · Context · Fix · AC · Risk · Blocked by → `docs/agents/issue-tracker.md` |
| Comment | `[role] [label] status` · Did · ✅ Done · ❌ Not done · Next · ≤ 8 lines |
| PR author notes | file + critical inline review comments: Purpose · What changed · Why it matters → `pr-author-notes.md` |

- NEVER chain steps with arrows. One step per line, lettered under Where.
- NEVER link screenshots. Embed a raw URL pinned to a sha.
- DON'T repeat file lists in status comments. DON'T write "Not verified" or "Next" in a PR body.
<!-- super-board:end -->

## Commits and PRs

- Format: see "Writing (super-board)" above.
