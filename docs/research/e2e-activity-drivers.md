# What drives each activity and turn (e2e)

Answers issue #124 (map #119). Read from code at branch `feat/hero-wave-canvas` (9c35548). No browser was run: Chromium for Testing 1259 is not installed on the research machine, so section 3 is reasoned, not measured.

Paths: `V` = `frontend/src/modules/voice-avatar`, `E` = `frontend/e2e`, `B` = `backend/app/call`.

## 0. The path a fake frame travels

The browser never sees TEXT or AUDIO frames. The Relay turns them into JSON messages.

| Fake model server sends | Relay does | Browser gets |
|---|---|---|
| AUDIO | forwards bytes (`B/router.py:123-125`); `UtteranceTracker.audio` flips `speaking` on RMS >= 0.01 and off after 3 quiet frames (`B/relay.py:206-207,241-251`) | audio -> `player.enqueue` (`V/engine/session.ts:58`); `speaking` message |
| TEXT (one word) | `tracker.text` strips the word, drops it if empty (`B/relay.py:253-256`); router still forwards the raw word as `assistant_text` (`B/router.py:127-129`); `full_response` after 1.0 s with no TEXT (`B/relay.py:209,262-265`) | `assistant_text`, later `full_response` |
| READY | `session_ready` (`B/router.py:150`) | status `connecting` -> `live` (`V/engine/session.ts:59-61`) |
| BUSY / ERROR / EOF | `error` message (`B/router.py:134-136`) | `endCall` (`V/engine/messages.ts:48-50`) |

`full_transcription` (the Learner's words) comes only from backend Whisper on the mic audio (`B/router.py:92-98`, `B/transcript.py:30-44,112-120`). The model server never sends it.

## 1. Activity

`activityOf(status, speaking, thinking)` is `V/libs/activity.ts:29-35`. Order: `idle` -> ready, `connecting` -> connecting, `speaking` -> speaking, `thinking` -> thinking, else listening. Speaking beats thinking. `muted` is not an activity; it dims the Orb (`V/components/CallScreen.tsx:59`). `ready` never reaches the call screen (`V/pages/index.tsx:11` shows the start screen when idle).

Observable surface: Orb `role="img"` `aria-label="Dundie avatar — <activity>"` (`V/components/HeroWaveCanvas.tsx:254-255`, `CallScreen.tsx:60`); status pill label (`ACTIVITY_STYLE`, `activity.ts:12-26`, via `CallStatusHud`); caption (`CallScreen.tsx:14-20,62`): "Connecting to Eimy...", "Listening intently...", "Thinking...", "Speaking gracefully...". No locator exists yet for the label or the pill (`E/pages/call-screen.ts:17-28` has only `speakingText`).

| Activity | Produced by | Leaves when | Fake can drive today? |
|---|---|---|---|
| connecting | `status === "connecting"`: set by `start()` (`session.ts:44`) | `session_ready` (`session.ts:59-61`), or `endCall` on error/close | Yes. Scenario `ready-delay` holds READY for `delayMs` (default 3000, `E/support/fake-model-server.ts:27,101-102`). In `normal` the window is only the connect + START/READY round trip: too short to assert. |
| listening | status `live`, `speaking` false, `thinking` false (`activity.ts:34`) | `speaking` true, or `thinking` true | Partly. Before the first tone: 3 input frames (`startDelayFrames`, `E/fixtures/eimy-reply.json:3`) at 80 ms is about 0.25-0.3 s after READY, too short to assert. After the tone: `speaking` falls and nothing re-triggers, so listening is stable to the end of the Call. Assert it after the reply, not before. |
| thinking | `full_transcription` -> `setSpeaking(false)`, `setThinking(true)` (`V/engine/messages.ts:16-21`). Cleared only by `speaking: true` (`V/store/call.store.ts:82`) or call end/reset. | `speaking: true` | **No.** It needs `full_transcription`, which needs Whisper. The supervisor starts the backend with `HF_HUB_OFFLINE=1` and an empty `HF_HOME` so Whisper fails fast (`E/support/supervisor.ts:73-76`); the failure is swallowed (`B/transcript.py:119-120`). No frame the fake can send produces it. |
| speaking | `speaking: true` message (`messages.ts:25-27`, `call.store.ts:82`); wins over thinking | `speaking: false` | Yes. Tone: 25 frames of 440 Hz at amplitude 0.3, RMS about 0.21 (`fake-model-server.ts:34-37,41-46`), from input frame 3 to 27. `speaking` true at about 0.25-0.3 s, false 3 quiet frames later (about 2.4-2.6 s). Once per Call. |

Gaps and quirks worth a decision:

- `full_response` does not clear `thinking` (`messages.ts:28-32`). A reply with no audio leaves the Orb in thinking. The fake cannot produce that (TEXT always comes with tone).
- `full_transcription` forces `speaking` false (`messages.ts:17`) while the Relay's tracker still believes Eimy is speaking, so no new `speaking: true` follows until she goes quiet and talks again (`relay.py:243-246`). Real-model barge-in only; not reachable with the fake.
- The fake emits one reply per Call: `eimyFrame(step)` is silent for `step >= 28`, forever (`fake-model-server.ts:38-49`). No second reply, no way to re-trigger.
- Whisper-less e2e also means the mic fixture (`E/fixtures/learner-speech.wav`) only feeds the silence limiter (`router.py:119-121`), never a "You" turn.

## 2. TEXT words -> Transcript turns

Pipeline: `assistant_text` -> `appendLive` -> `liveText` (`call.store.ts:78`). `CallSidebar` shows `liveText` as a pseudo-turn `{id:"live", speaker:"eimy"}` appended last (`V/components/CallSidebar.tsx:16`). `full_response` clears `liveText` and calls `addTurn("eimy", text)` (`messages.ts:29-30`). `Transcript` renders one `<li>` per turn: label "You"/"Eimy" + `<p>` (`V/components/Transcript.tsx:21-26`), `<ol aria-live="polite">`.

| Behavior | What the code does | Fake can drive? |
|---|---|---|
| Speaker | `full_transcription` -> "you" (`messages.ts:20`); `full_response` -> "eimy" (`messages.ts:30`) | Eimy only. No "you" turn without Whisper. |
| Merging words into one turn | Words join with one space into `liveText` (`call.store.ts:78`); on `full_response` the live row is replaced by one real turn. Words only merge for Eimy. | Yes: " Hello"," I"," am"," Eimy" (`eimy-reply.json:2`, 4 words at steps 3, 9, 15, 21). Live text has doubled spaces (fake words carry a leading space and the browser joins raw words with " "); final text is `Hello I am Eimy` (Relay strips and joins). `toContainText` normalizes whitespace, so both read the same. |
| Same speaker twice in a row | No merging. `addTurn` always appends (`call.store.ts:77`). Two `full_response` = two turns. | No (one reply per Call). |
| Where an Utterance ends (Eimy) | 1.0 s with no TEXT frame (`relay.py:209,262-265`), or `flush()` at hang up (`router.py:167-168`, but the socket is closing, so the send is swallowed `router.py:84-88`). **Not** when `speaking` goes false. | Yes: last word at step 21, `full_response` about 1 s later (about 2.7 s after READY). That is after `speaking` falls (about 2.5 s), so a live row shows with Orb already listening for a moment. |
| Where an Utterance ends (Learner) | 0.7 s quiet or 20 s cap, then Whisper (`transcript.py:23-25,78-79`) | No (Whisper off). |
| Speaker switch mid-reply | `full_transcription` adds a "you" turn but does not clear `liveText` (`messages.ts:16-21`). The live Eimy row stays last, so the "you" turn lands before it. | No. |
| Empty / whitespace TEXT | Relay drops it from the utterance (`relay.py:254-256`) but still forwards `assistant_text` (`router.py:129`). `appendLive("")` on non-empty live text appends a trailing space; if `liveText` is only whitespace (truthy) a live row shows with an empty `<p>`. No `full_response` for an all-empty reply. | Not with the shipped fixture; possible by editing `words` (`fixtures/README.md:18`). |
| Very long text | No clamp, no truncation; `<p>` is `text-2xl md:text-3xl`, list scrolls (`Transcript.tsx:19,24`). No `break-words`, so one long unbroken word overflows horizontally. Each render with a live row passes a new `shown` array, so smooth scroll-to-end re-fires per render (`Transcript.tsx:13-15`, `CallSidebar.tsx:16`). Frame limit: payload <= 64 KiB (`E/support/frames.ts:13`); the fake's parser rejects bigger inbound frames, the Relay's `_read_frame` has no cap (`relay.py:72-74`). | Via fixture words only. |
| Locator | `turn("Eimy")` is `listitem` filtered by `hasText` (`E/pages/call-screen.ts:45-47`): substring match. A "You" turn saying "Hello Eimy" also matches `turn("Eimy")`. | n/a |

## 3. Does headless Chromium play the tone so `call.outputLevel` moves?

Short answer: likely yes, not proven. Browser binary is not installed here, so no probe ran.

Chain: `ports.openPlayer()` runs inside `start()` (`session.ts:45`), which runs in the Start Call click handler. `AudioPlaybackService` builds `new AudioContext({sampleRate: 24000})` and an analyser into `destination` (`V/libs/audio-playback.ts:15-21`). `outputLevel.current` reads `player.level()` per frame (`session.ts:22-26`): RMS of the analyser's time-domain data x4 gain, clamped 0..1 (`V/libs/mic-level.ts:2-9`). Tone RMS 0.21 -> level 0.85 -> Orb `heard*1.6` -> 1 (`HeroWaveCanvas.tsx:128-132`).

| Question | Evidence | Verdict |
|---|---|---|
| Does the context run (not suspended)? | The app never calls `resume()` (defined `audio-playback.ts:34`, no caller in `V/`). The context is created in a user-gesture handler; Playwright `click()` is a real input event. Playwright 1.66 adds no `--autoplay-policy` switch (`playwright-core/lib/coreBundle.js:37119-37140,46050-46056`); config adds only `--use-fake-device-for-media-stream` and `--use-file-for-fake-audio-capture` (`E/playwright.config.ts:23-25`). | Probably running. If a click retry (`CallScreen.start`) is the activating event, still a gesture. |
| Does `--mute-audio` stop the analyser? | Headless adds `--mute-audio` (`coreBundle.js:46053`). That mutes the output sink; the Web Audio graph (and analyser) still runs. | Should not matter. |
| Does the existing audio spy prove it? | `installAudioSpy` counts `AudioBufferSourceNode.start` and buffer seconds (`call-screen.ts:6-15`); `happy-path.spec.ts:20-21` asserts count >= 5. `start()` succeeds on a suspended context, so this proves chunks were scheduled, not that anything was rendered. | No. |
| Is `outputLevel` observable from a test? | `call` is a module singleton, not on `window`. Orb is `role="img"` plus an opaque canvas. | No surface today. |

To close the doubt cheaply in a later ticket: extend the spy to wrap `AnalyserNode.prototype.getFloatTimeDomainData` and record the max RMS, plus `AudioContext.state`; or add a dev-only `window` hook. Assert `max RMS > 0` after the Eimy turn appears.

## Answer for the map

1. `thinking` and every "You" turn are out of reach of the fake model server: they come from backend Whisper, which the supervisor disables. Reaching them needs a backend seam (stub `transcribe`), a different supervisor env, or a decision to leave them to Vitest (`messages.test.ts`).
2. The fake already drives connecting (`ready-delay`), speaking (tone) and Eimy's merged turn. Listening is only assertable after the reply. One reply per Call; the whole reply is about 2.7 s after READY, so asserting a live row (before `full_response`) races a window of about 0.3 s.
3. `outputLevel` likely moves in headless Chromium, but nothing observes it. Any "Orb follows playback" test needs a new probe in the audio spy.
