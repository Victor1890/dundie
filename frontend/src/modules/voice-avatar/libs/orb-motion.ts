import type { Activity } from "./activity";

export type RGB = [number, number, number];

/** Muted while listening: the mic no longer drives anything. */
export function isSilenced(activity: Activity, muted: boolean): boolean {
	return muted && activity === "listening";
}

/** Fallback voice level, about 0..1, for when no real output level is available. */
export function speakingPulse(t: number): number {
	return 0.5 + 0.3 * Math.sin(t * 6) + 0.2 * Math.sin(t * 9.3);
}

/**
 * Energy the rings ease toward. 1 is the calm resting wobble.
 * `level` is the mic while listening and Eimy's voice while speaking.
 */
export function targetEnergy(activity: Activity, level: number, t: number, muted = false): number {
	if (isSilenced(activity, muted)) return 0.35;

	switch (activity) {
		case "speaking":
			return 1.2 + level * 1.4;
		case "listening":
			return 1 + level * 1.4;
		case "thinking":
			return 1.3 + 0.2 * Math.sin(t * 2);
		case "connecting":
			return 0.6;
		default:
			return 1;
	}
}

/** 0 is full opacity. 1 is the muted look. */
export function dimTarget(activity: Activity, muted: boolean): number {
	if (isSilenced(activity, muted)) return 1;

	return activity === "thinking" ? 0.25 : 0;
}

/** Ring opacity multiplier: faint while dialing in, a hairline while muted. */
export function ringAlphaTarget(activity: Activity, muted: boolean): number {
	if (isSilenced(activity, muted)) return 0.35;

	return activity === "connecting" ? 0.5 : 1;
}
