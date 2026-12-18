import { describe, expect, it } from "vitest";
import { formatDuration, formatLatency } from "./format";

describe("formatDuration", () => {
	it("pads minutes and seconds", () => {
		expect(formatDuration(0)).toBe("00:00");
		expect(formatDuration(65)).toBe("01:05");
		expect(formatDuration(3600)).toBe("60:00");
	});
});

describe("formatLatency", () => {
	it("rounds to whole milliseconds with a thousands separator", () => {
		expect(formatLatency(123.6)).toBe("124");
		expect(formatLatency(1234)).toBe("1,234");
	});
});
