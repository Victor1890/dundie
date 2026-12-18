// Speech RMS sits around 0.05 to 0.2; scale it so the orb uses most of its range.
const LEVEL_GAIN = 4;

/** Mic loudness for the visualizer: RMS of one chunk, scaled and clamped to 0..1. */
export function micLevel(samples: Float32Array): number {
	if (samples.length === 0) return 0;
	let sum = 0;
	for (const s of samples) sum += s * s;
	return Math.min(1, Math.sqrt(sum / samples.length) * LEVEL_GAIN);
}
