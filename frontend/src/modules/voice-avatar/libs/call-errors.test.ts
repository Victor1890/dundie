import { describe, expect, it } from "vitest";
import { errorText } from "./call-errors";

describe("call error messages", () => {
	it("tells the learner when Emma is busy", () => {
		expect(errorText("busy")).toContain("another call");
	});
	it("falls back for any other error", () => {
		expect(errorText("cannot reach model server")).toContain("could not start");
	});
});
