import { describe, expect, it } from "vitest";
import { dimTarget, isSilenced, ringAlphaTarget, speakingPulse, targetEnergy } from "./orb-motion";

describe("muted look", () => {
	it("applies only while listening", () => {
		expect(isSilenced("listening", true)).toBe(true);
		expect(isSilenced("listening", false)).toBe(false);
		expect(isSilenced("speaking", true)).toBe(false);
		expect(isSilenced("ready", true)).toBe(false);
	});

	it("dims fully when silenced and a little while thinking", () => {
		expect(dimTarget("listening", true)).toBe(1);
		expect(dimTarget("listening", false)).toBe(0);
		expect(dimTarget("thinking", false)).toBe(0.25);
		expect(dimTarget("speaking", true)).toBe(0);
	});

	it("flattens the rings when silenced and fades them while connecting", () => {
		expect(ringAlphaTarget("listening", true)).toBe(0.35);
		expect(ringAlphaTarget("connecting", false)).toBe(0.5);
		expect(ringAlphaTarget("speaking", false)).toBe(1);
	});

	it("ignores the mic level while silenced", () => {
		expect(targetEnergy("listening", 1, 0, true)).toBe(0.35);
		expect(targetEnergy("listening", 1, 0, false)).toBeCloseTo(2.4, 5);
	});
});

describe("targetEnergy", () => {
	it("is lowest while connecting and rises with Eimy's voice while speaking", () => {
		expect(targetEnergy("connecting", 0, 0)).toBe(0.6);
		expect(targetEnergy("ready", 0, 0)).toBe(1);
		expect(targetEnergy("speaking", 1, 0)).toBeGreaterThan(targetEnergy("speaking", 0, 0));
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
