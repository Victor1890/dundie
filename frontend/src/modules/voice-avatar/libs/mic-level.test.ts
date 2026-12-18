import { describe, expect, it } from "vitest";
import { micLevel } from "./mic-level";

describe("micLevel", () => {
	it("is 0 for silence and for an empty chunk", () => {
		expect(micLevel(new Float32Array(128))).toBe(0);
		expect(micLevel(new Float32Array(0))).toBe(0);
	});

	it("scales speech-level RMS into the 0..1 range", () => {
		const level = micLevel(new Float32Array(128).fill(0.1));
		expect(level).toBeCloseTo(0.4, 5);
	});

	it("clamps loud input to 1", () => {
		expect(micLevel(new Float32Array(128).fill(0.9))).toBe(1);
	});
});
