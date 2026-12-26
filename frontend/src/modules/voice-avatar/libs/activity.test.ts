import { describe, expect, it } from "vitest";
import { activityOf, callHint, statusAnnouncement } from "./activity";

describe("activityOf", () => {
	it("is ready when idle or waiting for the mic, and connecting until the model is ready", () => {
		expect(activityOf("idle", true)).toBe("ready");
		expect(activityOf("permission", false)).toBe("ready");
		expect(activityOf("connecting", false)).toBe("connecting");
	});

	it("is speaking or listening once live", () => {
		expect(activityOf("live", true)).toBe("speaking");
		expect(activityOf("live", false)).toBe("listening");
	});
});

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
		expect(callHint("live", false, false)).toBe("Say hello to start.");
		expect(callHint("live", false, true)).toBeNull();
		expect(callHint("live", true, false)).toBeNull();
		expect(callHint("connecting", false, false)).toContain("say hello");
		expect(callHint("idle", false, false)).toBeNull();
	});
});
