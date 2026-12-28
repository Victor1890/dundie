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
export function targetEnergy(activity: Activity, level: number, muted = false): number {
	if (isSilenced(activity, muted)) return 0.35;

	return (activity === "speaking" ? 1.2 : 1) + level * 1.4;
}

/** 0 is full opacity. 1 is the muted look. */
export function dimTarget(activity: Activity, muted: boolean): number {
	return isSilenced(activity, muted) ? 1 : 0;
}

/** Ring opacity multiplier: a hairline while muted. */
export function ringAlphaTarget(activity: Activity, muted: boolean): number {
	return isSilenced(activity, muted) ? 0.35 : 1;
}
