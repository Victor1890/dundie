# Chromium fake mic with Playwright (issue #81)

Parent: #79 (voice-avatar e2e plan). Unblocks: #85.

## Answer in one paragraph

Use Playwright's `chromium` channel (new headless) with two launch args, `--use-fake-device-for-media-stream` and `--use-file-for-fake-audio-capture=<abs path>.wav%noloop`. Grant or withhold the mic per test with `permissions: ['microphone']` on the context. Do not pass `--use-fake-ui-for-media-stream`: it would auto-accept and make the "mic denied" journey impossible. The WAV can be any normal PCM WAV; Chromium resamples. It works headless on Linux, so it fits CI. One catch: the app turns on echo cancellation, noise suppression and auto gain, which Chromium's own docs say will distort a fake-mic file. A speech fixture still comes through (measured below), a pure tone does not.

## Sources

- S1 Chromium `media/base/media_switches.cc` (flag comments): https://chromium.googlesource.com/chromium/src/+/main/media/base/media_switches.cc
- S2 Chromium `media/audio/fake_audio_input_stream.cc` (parses the flag): https://chromium.googlesource.com/chromium/src/+/main/media/audio/fake_audio_input_stream.cc
- S3 Chromium `media/audio/simple_sources.cc` (`FileSource`: load, loop, convert): https://chromium.googlesource.com/chromium/src/+/main/media/audio/simple_sources.cc
- S4 Chromium `media/audio/wav_audio_handler.cc` (accepted WAV encodings): https://chromium.googlesource.com/chromium/src/+/main/media/audio/wav_audio_handler.cc
- S5 Chromium `content/public/common/content_switches.cc` (fake-ui and auto-accept flags): https://chromium.googlesource.com/chromium/src/+/main/content/public/common/content_switches.cc
- S6 Playwright `BrowserContext.grantPermissions` / `permissions` option: https://playwright.dev/docs/api/class-browsercontext#browser-context-grant-permissions
- S7 Playwright `launchOptions`, `headless`, `channel`: https://playwright.dev/docs/api/class-testoptions
- S8 Playwright browsers page (headless shell vs new headless, CI install): https://playwright.dev/docs/browsers
- S9 Playwright source, `microphone` maps to Chromium `audioCapture`: `packages/playwright-core/src/server/chromium/crBrowser.ts`
- M Measured: experiments run 2026-12-18 with Playwright 1.66.1 driving Chrome for Testing 159.0.8154.6 and the matching chromium-headless-shell (build 1255) on Linux. Probe page called `getUserMedia`, routed it into a 24 kHz `AudioContext` and logged RMS every 100 ms.

## Flags

| Flag | What it does | Source |
|---|---|---|
| `--use-fake-device-for-media-stream` | Replaces real camera and mic with fake devices. The mic shows as "Fake Default Audio Input". | S1, M |
| `--use-file-for-fake-audio-capture=<path>[%noloop]` | Plays a `.wav` as the mic. Needs the fake-device flag. Without it the fake mic emits a beep (M: a 0.3 RMS click every 0.5 s). | S1, M |
| `--use-fake-ui-for-media-stream` | Bypasses the permission prompt. Chromium's own comment says to prefer `--auto-accept-camera-and-microphone-capture`. Not wanted here, see Denied below. | S5 |

## WAV file requirements

- Container: RIFF WAVE. `FileSource` reads the whole file into memory; empty or unreadable files fail (S3).
- Encoding accepted: PCM 8, 16 or 32 bit; IEEE float 32 or 64 bit; WAVE_FORMAT_EXTENSIBLE only if valid bits equal bits per sample. Channels: 1 up to the Chromium max (S4).
- Sample rate and channel count: no fixed requirement. `FileSource` feeds the file through an `AudioConverter` to the stream's parameters (S3). M: a 48 kHz stereo file and a 24 kHz mono file both worked.
- Recommendation: 16-bit PCM mono 24 kHz, the rate the app's `AudioContext` uses. Make it with `ffmpeg -i in.wav -ar 24000 -ac 1 -c:a pcm_s16le out.wav`. Mono 24 kHz is a choice, not a requirement.
- Invalid file: Chromium logs an error and the source returns no frames (S3). M: a missing path does not reject `getUserMedia`; the mic is open and silent (RMS 0). A typo in the path therefore shows up as a "We cannot hear you" warning, not a test setup error. Assert the file exists in the fixture helper.

## Looping

- Default is loop; the file restarts at its end (S1, S2, S3). M: a 1.5 s file with 0.6 s tone and 0.9 s silence repeated every 1.5 s.
- `%noloop` appended to the path plays once, then the source returns no frames (S1, S2, S3). Any other suffix after `%` aborts the browser with a failed `CHECK` (S2).
- Playback starts when the stream is created, i.e. at `getUserMedia`, not at page load (M: tone began in the first 100 ms sample). A fixture starts when the app opens the mic after the Start Call click.
- Recommended: use `%noloop` and pad the WAV with at least 1 s of trailing silence. M: with a pure-tone file and `%noloop` the level stayed at tone level for the whole 4 s window, past the 1.5 s file length. A silence-padded file with `%noloop` stopped as expected. I did not find out why the tone case differed; pad the file and do not rely on the end-of-file edge.
- The `%` in the arg is passed straight to Chromium by Playwright (no shell), so no quoting is needed.

## Permission: grant and deny

- Grant: `browser.newContext({ permissions: ['microphone'] })` or `context.grantPermissions(['microphone'])` (S6). Playwright maps it to Chromium `audioCapture` (S9).
- Deny: create the context without the permission. M (full Chromium, new headless): `getUserMedia` rejects with `NotAllowedError: Permission denied`. `permissions: []` behaves the same. This is what the "mic denied" journey needs, and it is a real browser denial, not a stub.
- Revoke mid-test: `context.clearPermissions()` (S6). Not measured; a call already holding a stream is not covered by this research.
- Headless shell caveat (M): the default headless mode (`chromium-headless-shell`) does not honour `grantPermissions`. With the fake device but no fake-ui flag, `getUserMedia` rejects with `NotSupportedError: Not supported`, granted or not. It only works there with `--use-fake-ui-for-media-stream` or `--auto-accept-camera-and-microphone-capture`, and then denial cannot be simulated by permissions. So set `channel: 'chromium'`. Playwright says that channel opts into new headless, "the real Chrome browser" (S7, S8).
- If the shell must be used, simulate denial with `page.addInitScript` replacing `navigator.mediaDevices.getUserMedia` with a function that rejects `new DOMException('Permission denied', 'NotAllowedError')`. Not recommended: it skips the browser path.

## Headless and CI

- M: works headless on Linux with no display, both in the shell and in the `chromium` channel (with the caveat above).
- Install in CI for the new-headless setup: `npx playwright install --with-deps --no-shell chromium` (S8). Linux system deps via `--with-deps` or `install-deps` (S8).
- `launchOptions.args` is the config hook, with Playwright's warning that custom args can break Playwright (S7):

```ts
// frontend/e2e/playwright.config.ts (sketch, not tested as a config)
use: {
  channel: 'chromium',
  launchOptions: {
    args: [
      '--use-fake-device-for-media-stream',
      `--use-file-for-fake-audio-capture=${path.resolve('e2e/fixtures/learner.wav')}%noloop`,
    ],
  },
  permissions: ['microphone'],         // granted by default
},
// mic-denied test: test.use({ permissions: [] })
```

- The path must be absolute; resolve it in config. Args are per browser launch, so one fixture per Playwright project. A per-test fixture needs a separate project or a fixture that launches its own browser.

## What the app needs (cross-check)

Code is on branch `refactor/voice-avatar-call-engine` (`engine/runtime.ts`, `engine/session.ts`, `libs/mic-monitor.ts`, `libs/call-errors.ts`); it is not on `main` yet.

- Capture: `getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true }, video: false })`, then `new AudioContext({ sampleRate: 24000 })` and the worklet `/worklets/audio-processor.js` (`runtime.ts`). Chromium resamples the fixture for the context, so the fixture rate is free. M: track rate showed 44100 or 48000 while the context ran at 24000.
- Processing flags: S1 says to disable audio processing for fake files "lest your audio file will play back distorted". The app cannot, because it hard-codes the constraints. M: a 300 Hz tone with the app's constraints fell from RMS 0.044 to 0.005 within a second (stationary tone treated as noise). An espeak-ng speech file with the same constraints stayed at RMS 0.01 to 0.28, i.e. survives. Use a speech fixture, not a tone. Level was not compared sample by sample, so do not assert exact audio; assert the call reached connected and the mic warning is absent.
- Silence warning: `MicMonitor` raises "We cannot hear you..." if RMS stays under 0.02 for 20 s with no speech heard (`mic-monitor.ts`). A fixture with speech in the first 20 s avoids it; a silent or tail-only fixture exercises it (journey "silence limits"). A missing fixture path also exercises it by accident.
- Clipping warning: 1 % of samples at 0.99 full scale over 3 s. Keep the fixture below that; ffmpeg `volume` to about -3 dB.
- Mute: `track.enabled = false` (`runtime.ts`). Fake mic keeps playing; the app drops chunks. Unaffected by the file.
- Denied: `openMic` rejects, `session.ts` calls `events.onError(err.message)`; `call-errors.ts` turns any message other than `busy` into "The call could not start. Try again in a moment." (or "The call ended unexpectedly." if started). So the denied journey asserts that text. It does not distinguish denied from other failures, which is worth a ticket for #85 if a distinct message is wanted.
- Secure context: `getUserMedia` needs a secure context; `http://localhost` qualifies (M, probe ran on `http://localhost`). A CI base URL on a non-localhost HTTP origin would fail.
- Not checked: `useSpeechRecognition.ts` uses Web Speech, which does not read the fake device. Whether transcripts appear in e2e is a separate question for the plan.

## Open items for #85 / #79

- Fixture: record or synthesize a short English learner utterance (espeak-ng was enough for the probe), 24 kHz mono 16-bit, about -3 dB, 1 s trailing silence. Commit it under `frontend/e2e/fixtures/`.
- Pick `channel: 'chromium'` for the whole suite, not only the denied test, so the grant path is the same one the denied test varies.
- Chromium and Playwright versions here were newer than anything pinned in the repo; re-run the probe once the repo pins Playwright.
