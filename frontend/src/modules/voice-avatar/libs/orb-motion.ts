import type { Activity } from "./activity";

/** Muted while listening: the mic no longer drives anything. */
export function isSilenced(activity: Activity, muted: boolean): boolean {
	return muted && activity === "listening";
}

/**
 * Energy the rings ease toward. 1 is the calm resting wobble.
 * `level` is the mic while listening and Eimy's voice while speaking.
 */
export function targetEnergy(activity: Activity, level: number, muted = false): number {
	if (isSilenced(activity, muted)) return 0.35;

	return (activity === "speaking" ? 1.2 : 1) + level * 1.4;
}
