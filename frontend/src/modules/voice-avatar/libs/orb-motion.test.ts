import { describe, expect, it } from "vitest";
import { isSilenced, targetEnergy } from "./orb-motion";

describe("muted look", () => {
	it("applies only while listening", () => {
		expect(isSilenced("listening", true)).toBe(true);
		expect(isSilenced("listening", false)).toBe(false);
		expect(isSilenced("speaking", true)).toBe(false);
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
