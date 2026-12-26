import { describe, expect, it } from "vitest";
import { endedText, warningText } from "./call-limits";

describe("call limit messages", () => {
	it("warns about silence with a way out", () => {
		expect(warningText("silence", 60)).toContain("unless you speak");
	});
	it("tells a muted learner to unmute first", () => {
		expect(warningText("silence", 30, true)).toContain("unmute and speak");
		expect(warningText("time_limit", 30, true)).toContain("time limit");
	});
	it("warns about the time limit", () => {
		expect(warningText("time_limit", 60)).toContain("time limit");
	});
	it("names the reason after the call ends", () => {
		expect(endedText("silence")).toContain("did not hear you");
		expect(endedText("time_limit")).toContain("time limit");
	});
});
