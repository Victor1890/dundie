# AGENTS.md

Dundie: real-time AI English-teacher voice assistant. FastAPI voice pipeline + TanStack Start / React 19 client.

## Commands

| Task | Command |
|---|---|
| Backend setup | `cd backend && scripts/setup.sh` |
| Backend run (:4000) | `cd backend && python -m app` |
| Backend test | `cd backend && uv run pytest` |
| Backend lint, types | `cd backend && ruff check . && mypy app` |
| Model server setup, Linux | `cd server-duplex-rust && scripts/setup-duplex.sh` |
| Model server run (:4100), Linux | `cd server-duplex-rust && scripts/run-duplex.sh` |
| Model server test, Linux | `cd server-duplex-rust && cargo test --no-default-features` |
| Model server setup, macOS | `cd duplex && scripts/setup-duplex.sh` |
| Model server run (:4100), macOS | `cd duplex && scripts/run-duplex.sh` |
| Model server test, macOS | `cd duplex && uv run pytest` |
| Frontend install | `cd frontend && pnpm install` |
| Frontend run (:3000) | `cd frontend && pnpm dev` |
| Frontend test | `cd frontend && pnpm test` |
| Frontend check, build | `cd frontend && pnpm check && pnpm build` |
| Frontend e2e (local only, not in CI) | `cd frontend && pnpm e2e` |

## Where things live

| Path | What |
|---|---|
| `backend/app/` | pipeline server |
| `backend/AGENTS.md` | backend rules; READ before backend work |
| `server-duplex-rust/` | PersonaPlex model server, Linux (Rust, CUDA) |
| `server-duplex-rust/AGENTS.md` | Rust server rules; READ before Rust server work |
| `duplex/` | PersonaPlex model server, macOS (MLX) |
| `duplex/AGENTS.md` | duplex rules; READ before duplex work |
| `frontend/src/` | browser client |
| `frontend/docs/design-system-guide.md` | design system |
| `docs/super-board/PROJECT.md` | project overview |

## Conventions

- No monorepo tooling. Run each app from its own directory.
- Python tools via `uv`. JS via `pnpm`.
- Frontend: a `className` that depends on a condition goes through `cn()` from `@/shared/utils`. NEVER a bare ternary, template literal or string concat: `className={cn(paused ? "text-muted-foreground" : "text-foreground")}`.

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
