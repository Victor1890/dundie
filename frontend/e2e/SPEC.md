# e2e spec: HeroWaveCanvas, Transcript, Controls

Decided on the wayfinder map "e2e: HeroWaveCanvas, Transcript, Controls map" (issue 119).
Each section links the ticket that holds the detail.
This file writes no test code. Super Board builds from the slices at the end.

Terms follow `GLOSSARY.md`: Learner, Eimy, Call, Utterance, Orb.

## Scope

- Tested as the Learner sees them through the call screen.
- Local only: `pnpm e2e`. Not in CI.
- Out: unit and component tests, `CallSidebar` and Grammar Lab, backend internals,
  screenshot-diff visual regression, CI wiring, the start-screen Orb.

## What the fake can drive

Source: ticket "trace what drives each activity and turn".

- `connecting`: scenario `ready-delay` holds READY (3 s default).
- `speaking`: one 2 s tone per Call.
- Eimy's turn: one merged turn, "Hello I am Eimy".
- `thinking` and every "You" turn need `full_transcription`, which only backend Whisper emits.
- The supervisor starts the backend with Whisper off (`support/supervisor.ts`).

## Harness changes

Sources: tickets "how to reach thinking and You turns" and "file layout, profiles, runtime
budget and flake policy".

- Stub transcriber: an e2e-only launcher starts the backend and replaces `call.router._transcribe`.
  - Returns one fixed Learner line, exported from the fixtures.
  - The line never contains the word "Eimy".
  - No production code changes.
  - Always on, in every profile. No new profile.
- New fake scenario `reply-after-learner`, chosen per test with `setScenario`.
  - Eimy's reply starts 2.2 s after the Learner's mic goes quiet.
  - `thinking` then lasts about 1.5 s.
  - Carries a per-scenario override of the reply words.
  - The default `normal` scenario is unchanged.
- `CallScreen.turn()` matches the speaker label exactly, not by substring.
- `CallScreen` gets Orb locators (Orb, caption, status pill) and a reader for the recorded label sequence.
- `support/orb-probes.ts` holds the probe init script and the canvas sampler.
- No per-component page classes.

## Layout

- One folder per component under `frontend/e2e/`: `transcript/`, `controls/`, `orb/`.
- Each matrix row is a test.
- Shared helpers live in `support/`.
- `journeys/` stays as it is.
- Runtime: one shared Call per journey, separate tests only for rows with different setup.
- Ceilings: 30 s per test, about 6 minutes for the whole e2e suite.

## How a test observes the Orb

Source: ticket "how a test observes the Orb". Measured in a throwaway prototype.

- The `aria-label` is watched every animation frame by an init script, and the distinct values are recorded.
- `AudioContext.state` is recorded; it reaches `running` about 1.2 s after Start Call.
- Playback level: an init script spies `AnalyserNode` time-domain reads and keeps the peak.
  - Peak is 0.30 while Eimy speaks in headless Chromium.
- Canvas: a sampler reports lit-pixel count, ring radius range, and mean color.
  - Ring radius is 0.30 to 0.51 of the canvas width.
  - Mean color is about the resolved `--primary`.
  - Lit-pixel count varies between frames, so never assert it exactly.
- No production test seam.
- The connecting arc is empty if sampled right after Start Call. Hold `connecting` with a long `ready-delay`, wait, then sample.

## Flake policy

- No retries. A flaky test is a bug in the test.
- No fixed sleeps, except canvas settle waits of 500 ms or less.
- Transient states (`connecting`, `thinking`) are asserted from the recorded label sequence, not by catching a live moment.
- Canvas and level assertions use ranges and relative comparisons, never exact values.

## Transcript matrix

Source: ticket "Transcript scenario matrix".

| Row | Assert |
|---|---|
| Empty | Live Call with no turns: the list has zero items. |
| Live row streams | Eimy's words grow in a live row, then collapse into exactly one Eimy turn with no duplicate. |
| Order and labels | The "You" stub line first, then "Hello I am Eimy". Labels match exactly. |
| Cleared on next Call | After End call and a new Call, the previous turns are gone. |
| Cleared on limit or drop | A Call that ends by a limit or a backend drop leaves no turns. One extra assertion on the existing failure journeys. |
| Long reply | The fixture sends many words. The newest line sits inside the scroll container's visible area after smooth scroll settles. Runs on desktop and once at 390x844 with an inline `test.use`. |
| Accessibility | The `ol` has `aria-live="polite"`, the Transcript tab is selected by default, the panel has role `tabpanel`. |

Rows 1 to 3 and the accessibility row share one Call.

## Controls matrix

Source: ticket "Controls scenario matrix".

Existing journeys stay and count as covered: "mute pauses the call clock" and "silence limit: muting past the limit".

| Row | Assert |
|---|---|
| Initial | Mute shows with `aria-pressed=false`, End call is visible, both are enabled while connecting. |
| Toggle | Mute becomes "Unmute" with `aria-pressed=true`, and back. |
| Mute gates the mic | The fake's `/stats` frame count has a delta of zero over about 1 s while muted and a positive delta after Unmute. |
| Reply unaffected | Eimy's reply keeps playing and the Transcript keeps filling while muted. |
| Mute while connecting | Mute held through a long `ready-delay` stays muted after READY and no frames are sent. |
| End call while connecting | Returns to the start screen with no notice, the fake sees the socket close, a new Call can start. |
| End call mid-reply | Same assertions, taken while Eimy speaks. |
| Keyboard | Tab to Mute and press Space or Enter to toggle. Tab to End call and press Enter to end. |

## Orb matrix

Source: ticket "Orb state matrix".

| Row | Assert |
|---|---|
| Journey | The distinct `aria-label`s are, in order: connecting, listening, thinking, speaking, listening. |
| Companions | At each state the caption and the status pill agree with the label (see table below). |
| Canvas | In listening, thinking and speaking after a short settle: lit pixels exist, ring radius is in range, mean color is within a tolerance of `--primary`. |
| Connecting canvas | Hold with a long `ready-delay`, wait, then sample. |
| Muted | The label stays `listening`. The mean alpha is dimmer than the unmuted sample by a margin. |
| Reduced motion | With `reduce` emulated: the label sequence still runs, the three Orb layers have `animation-name: none`, and two snapshots taken in held `connecting` are identical. |
| Playback level | The `AnalyserNode` peak is above about 0.05 while Eimy speaks and about 0 after she goes quiet. |

| Activity | Caption | Pill |
|---|---|---|
| connecting | Connecting to Eimy... | Connecting |
| listening | Listening intently... | Listening |
| thinking | Thinking... | Thinking |
| speaking | Speaking gracefully... | Speaking |

- Muted is not an activity. It only dims the Orb while listening.
- The Orb's color never changes. The status pill color does.
- Rows Journey, Companions, Canvas and Playback level share one Call.

## Known quirks, not asserted

Asserting a bug bakes it in. File these as `bug` tickets; they are not build tickets.

- `full_response` does not clear `thinking`. A reply with no audio leaves the Orb in `thinking`.
- `muted` is not reset when a Call ends. The next Call starts muted.
- Whitespace-only live text shows a Transcript row with an empty paragraph.
- A long unbroken word overflows the Transcript sideways.
- Smooth scroll re-fires on every render while a live row shows.
- ArrowRight opens the disabled Grammar Lab tab (`CallSidebar`, out of scope).

## Build slices

Source: ticket "slice the spec into build tickets".

- Each slice is one PR under 400 changed lines.
- No labels. Titles read `🧪 [test] e2e: <what>`.
- Gate on each spec slice: its rows pass, then three consecutive green `pnpm e2e` runs.

| Slice | Content | Blocked by |
|---|---|---|
| 1 Harness | Stub launcher and supervisor change, `reply-after-learner`, exact `turn()`. Existing journeys must pass with the stub on. | None |
| 2 Orb probes | `support/orb-probes.ts`, Orb locators and label reader on `CallScreen`. | None |
| 3 Transcript specs | The Transcript matrix. | 1 |
| 4 Controls specs | The Controls matrix. | 1 |
| 5 Orb journey spec | Journey, companions, canvas, playback level. | 1, 2 |
| 6 Orb variant specs | Muted, reduced motion, held connecting. | 2, 5 |

## Prerequisite

- The Playwright config expects the Chromium build that matches the installed Playwright version.
- Run `pnpm exec playwright install` before `pnpm e2e` if the browser is missing.
