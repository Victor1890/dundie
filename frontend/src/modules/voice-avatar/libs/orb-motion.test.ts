import { describe, expect, it } from "vitest";
import { dimTarget, isSilenced, ringAlphaTarget, speakingPulse, targetEnergy } from "./orb-motion";

describe("muted look", () => {
	it("applies only while listening", () => {
		expect(isSilenced("listening", true)).toBe(true);
		expect(isSilenced("listening", false)).toBe(false);
		expect(isSilenced("speaking", true)).toBe(false);
	});

	it("dims only when silenced", () => {
		expect(dimTarget("listening", true)).toBe(1);
		expect(dimTarget("listening", false)).toBe(0);
		expect(dimTarget("speaking", true)).toBe(0);
	});

	it("flattens the rings when silenced", () => {
		expect(ringAlphaTarget("listening", true)).toBe(0.35);
		expect(ringAlphaTarget("speaking", false)).toBe(1);
	});

	it("ignores the mic level while silenced", () => {
		expect(targetEnergy("listening", 1, true)).toBe(0.35);
		expect(targetEnergy("listening", 1, false)).toBeCloseTo(2.4, 5);
	});
});

describe("targetEnergy", () => {
	it("rises with Eimy's voice while speaking", () => {
		expect(targetEnergy("speaking", 1)).toBeGreaterThan(targetEnergy("speaking", 0));
	});
});

describe("speakingPulse", () => {
	it("stays in a sane range", () => {
		for (let t = 0; t < 20; t += 0.01) {
			const p = speakingPulse(t);
			expect(p).toBeGreaterThanOrEqual(0);
			expect(p).toBeLessThanOrEqual(1);
		}
	});
});
