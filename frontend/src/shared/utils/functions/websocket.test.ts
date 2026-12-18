import { describe, expect, it } from "vitest";
import { isAbsoluteWebSocketUrl } from "./url";
import { joinWebSocketUrl } from "./websocket";

describe("joinWebSocketUrl", () => {
	it("joins with or without slashes", () => {
		expect(joinWebSocketUrl("ws://h:4000/ws", "transcriptions")).toBe("ws://h:4000/ws/transcriptions");
		expect(joinWebSocketUrl("ws://h:4000/ws/", "/transcriptions")).toBe("ws://h:4000/ws/transcriptions");
	});
});

describe("isAbsoluteWebSocketUrl", () => {
	it("accepts ws and wss only", () => {
		expect(isAbsoluteWebSocketUrl("ws://a")).toBe(true);
		expect(isAbsoluteWebSocketUrl("wss://a")).toBe(true);
		expect(isAbsoluteWebSocketUrl("/ws")).toBe(false);
		expect(isAbsoluteWebSocketUrl("https://a")).toBe(false);
	});
});
