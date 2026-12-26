import { describe, expect, it } from "vitest";
import { activityOf } from "./activity";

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
