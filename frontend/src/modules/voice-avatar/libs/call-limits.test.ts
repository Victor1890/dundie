import { describe, expect, it } from "vitest";
import { warningText } from "./call-limits";

describe("silence warning", () => {
	it("offers a way out", () => {
		expect(warningText(60)).toContain("unless you speak");
	});
	it("tells a muted learner to unmute first", () => {
		expect(warningText(30, true)).toContain("unmute and speak");
	});
	it("counts only the last 10 seconds, in good English", () => {
		expect(warningText(60)).toContain("will end soon unless");
		expect(warningText(11)).toContain("will end soon unless");
		expect(warningText(10)).toContain("in 10 seconds");
		expect(warningText(2)).toContain("in 2 seconds");
		expect(warningText(1)).toContain("in 1 second ");
		expect(warningText(0)).toContain("will end now");
	});
});
