# QA report · issue 93 · v1 · head d24ee02

Local tests: `cd frontend && pnpm e2e`

| Run | Result |
|---|---|
| pnpm e2e #1 | 21 passed (51.9s) |
| pnpm e2e #2 | 21 passed (44.2s) |
| pnpm e2e #3 | 21 passed (44.8s) |
| pnpm typecheck | clean |
| pnpm test (vitest) | 58 passed |

AC1 six journeys: `frontend/e2e/journeys/failures.spec.ts` has six named tests (mic denied, busy, mute clock, ERROR, drop, down), all green 3 of 3 runs.
AC2 reset: `test.beforeEach/afterEach(resetFake)` calls `POST /reset`.
AC3 no skip: grep for `test.skip` and `.skip(` in `frontend/e2e` finds none.

Test gaps (not written, Medium/Low): the mute test relies on a real 250 ms wait; `engine/call.ts` onError change has no unit test.
