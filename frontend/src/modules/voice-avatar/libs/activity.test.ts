import { describe, expect, it } from "vitest";
import { callHint, statusAnnouncement } from "./activity";

describe("statusAnnouncement", () => {
	it("says mute only once the call is live, and nothing with no call", () => {
		expect(statusAnnouncement("idle", true)).toBe("");
		expect(statusAnnouncement("connecting", true)).toContain("Connecting");
		expect(statusAnnouncement("live", true)).toContain("muted");
		expect(statusAnnouncement("live", false)).toContain("Connected");
	});
});

describe("callHint", () => {
	it("asks the learner to start, until someone has spoken or they mute", () => {
		expect(callHint(false, false)).toBe("Say hello to start.");
		expect(callHint(false, true)).toBeNull();
		expect(callHint(true, false)).toBeNull();
	});
});
