export type MicWarning = string | null;

export const SILENT_MESSAGE = "We cannot hear you. Check that your microphone is not muted and is the right one.";
export const CLIPPING_MESSAGE = "Your microphone is too loud. Lower the input volume in system settings.";

// Starting values; tune after the live test.
const SILENCE_AFTER_MS = 20_000;
const SPEECH_RMS = 0.02;
const FULL_SCALE = 0.99;
const CLIP_RATIO = 0.01;
const CLIP_WINDOW_MS = 3_000;

/** Watches mic chunks and reports a warning (or null). Time is passed in, so it is testable. */
export class MicMonitor {
	private startedAt: number | null = null;
	private muted = false;
	private heardSpeech = false;
	private warning: MicWarning = null;
	private lastClipAt = 0;
	private window: { t: number; n: number; clipped: number }[] = [];

	constructor(private readonly onChange: (warning: MicWarning) => void) {}

	start(now: number): void {
		this.reset();
		this.startedAt = now;
	}

	/** A deliberate mute is not a fault: ignore chunks while muted, restart the silence clock on unmute. */
	setMuted(muted: boolean, now: number): void {
		if (muted === this.muted) return;
		this.muted = muted;
		if (muted) {
			this.window = [];
			if (this.warning === SILENT_MESSAGE) this.set(null);
		} else if (this.startedAt !== null) {
			this.startedAt = now;
		}
	}

	/** Clears the call state. `muted` mirrors the UI toggle, so it survives a reset. */
	reset(): void {
		this.startedAt = null;
		this.heardSpeech = false;
		this.lastClipAt = 0;
		this.window = [];
		this.set(null);
	}

	push(samples: Float32Array, now: number): void {
		if (this.startedAt === null || this.muted || samples.length === 0) return;

		let sum = 0;
		let clipped = 0;
		for (const s of samples) {
			sum += s * s;
			if (Math.abs(s) >= FULL_SCALE) clipped++;
		}

		this.window.push({ t: now, n: samples.length, clipped });
		while (this.window[0] && now - this.window[0].t >= CLIP_WINDOW_MS) this.window.shift();
		let n = 0;
		let c = 0;
		for (const w of this.window) {
			n += w.n;
			c += w.clipped;
		}

		if (clipped > 0) this.lastClipAt = now;
		if (c / n >= CLIP_RATIO) {
			this.set(CLIPPING_MESSAGE);
			return;
		}
		if (this.warning === CLIPPING_MESSAGE && now - this.lastClipAt >= CLIP_WINDOW_MS) this.set(null);

		if (Math.sqrt(sum / samples.length) >= SPEECH_RMS) {
			this.heardSpeech = true;
			if (this.warning === SILENT_MESSAGE) this.set(null);
		} else if (!this.heardSpeech && this.warning === null && now - this.startedAt >= SILENCE_AFTER_MS) {
			this.set(SILENT_MESSAGE);
		}
	}

	private set(w: MicWarning): void {
		if (w === this.warning) return;
		this.warning = w;
		this.onChange(w);
	}
}
