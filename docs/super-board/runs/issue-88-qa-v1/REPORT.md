# QA v1 · issue #88 · head 1133d04

| AC | Result | Proof |
|---|---|---|
| Mid-call drop ends call, "The call ended unexpectedly." | pass | session.test.ts "reports a socket close mid-call as an unexpected end" |
| Down at start, "The call could not start. Try again in a moment." | pass | session.test.ts "reports a socket close before session_ready as a failed start" |
| No auto reconnect | pass | manager.test.ts "with reconnect disabled..." (60 s fake timers, 1 socket, state failed) |
| Unit tests cover both notices | pass | the two tests above |

Local tests: `cd frontend && pnpm test` 62 passed, `pnpm check` clean, `tsc --noEmit` clean.
Code read: a stop or a server `error`/`call_ended` bumps the epoch, so the later close is ignored (no double notice).
Not run: `pnpm e2e journeys/failures` (drop and down journeys exist). Port 4100 was held by another process, which QA did not stop.
Test gaps (not written, Medium): runtime.ts wiring `reconnect: { enabled: false }` and `failed` mapping has no test; the 5 s bound is covered only by the e2e journeys.
