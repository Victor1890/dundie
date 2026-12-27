import { describe, expect, it } from "vitest";
import { formatDuration } from "./format";

describe("formatDuration", () => {
	it("pads minutes and seconds", () => {
		expect(formatDuration(0)).toBe("00:00");
		expect(formatDuration(65)).toBe("01:05");
		expect(formatDuration(3600)).toBe("60:00");
	});
});
