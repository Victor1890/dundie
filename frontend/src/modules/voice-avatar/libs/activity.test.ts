import { describe, expect, it } from "vitest";
import { activityOf } from "./activity";

describe("activityOf", () => {
	it("is ready when idle and connecting until the model is ready", () => {
		expect(activityOf("idle", true, true)).toBe("ready");
		expect(activityOf("connecting", false, false)).toBe("connecting");
	});

	it("prefers speaking over thinking over listening once live", () => {
		expect(activityOf("live", true, true)).toBe("speaking");
		expect(activityOf("live", false, true)).toBe("thinking");
		expect(activityOf("live", false, false)).toBe("listening");
	});
});
