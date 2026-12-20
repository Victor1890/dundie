# e2e fixtures

## learner-speech.wav

Fake microphone input for Chromium (`--use-file-for-fake-audio-capture`).
16-bit mono 24 kHz English speech, then 2 s of trailing silence. Generated once and committed.
Regenerate (needs `espeak-ng` and `ffmpeg`), from `frontend/e2e`:

```sh
espeak-ng -v en-us -s 150 --stdout "Hello Eimy. I want to practice my English today." \
  | ffmpeg -y -i - -ar 24000 -ac 1 -c:a pcm_s16le -af "apad=pad_dur=2" fixtures/learner-speech.wav
```

## eimy-reply.json

Script of Eimy's `normal` reply, loaded by the fake model server.

- `words`: TEXT frames, one per word.
- `startDelayFrames`: input frames after READY before Eimy speaks.
- `wordSpacingFrames`: input frames between words.
- `toneAmplitude`: peak amplitude of the 440 Hz tone (RMS is about 0.7 of it).
