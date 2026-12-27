import { describe, expect, it } from "vitest";
import { errorText } from "./call-errors";

describe("call error messages", () => {
	it("tells the learner when Eimy is busy", () => {
		expect(errorText("busy")).toContain("another call");
	});
	it("falls back for any other error", () => {
		expect(errorText("cannot reach model server")).toContain("could not start");
	});
	it("tells the learner how to fix the microphone, even once live", () => {
		expect(errorText("NotAllowedError")).toContain("Allow it");
		expect(errorText("NotFoundError", true)).toContain("Connect one");
		expect(errorText("InsecurePage")).toContain("https://");
		expect(errorText("NoMicSupport")).toContain("Chrome or Safari");
	});
	it("says the call ended when it had already started", () => {
		expect(errorText("model server closed the connection", true)).toContain("ended");
	});
});
