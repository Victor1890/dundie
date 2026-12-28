import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { WebSocketConnectionManager } from "./manager";

class FakeSocket {
	static OPEN = 1;
	static CONNECTING = 0;
	static instances: FakeSocket[] = [];
	readyState = FakeSocket.CONNECTING;
	binaryType = "blob";
	sent: unknown[] = [];
	closed: { code?: number; reason?: string } | null = null;
	onopen: (() => void) | null = null;
	onmessage: ((e: { data: unknown }) => void) | null = null;
	onerror: (() => void) | null = null;
	onclose: ((e: { code: number; reason: string }) => void) | null = null;
	constructor(readonly url: string) {
		FakeSocket.instances.push(this);
	}
	send(data: unknown) {
		this.sent.push(data);
	}
	close(code?: number, reason?: string) {
		this.closed = { code, reason };
		this.readyState = 3;
	}
	open() {
		this.readyState = FakeSocket.OPEN;
		this.onopen?.();
	}
}

const passthrough = { parseMessage: (d: unknown) => d, serializeMessage: (m: unknown) => m as string };

beforeEach(() => {
	FakeSocket.instances = [];
	vi.stubGlobal("WebSocket", FakeSocket);
});
afterEach(() => vi.unstubAllGlobals());

describe("WebSocketConnectionManager", () => {
	it("resolves a relative path against the base url", () => {
		const m = new WebSocketConnectionManager({ baseUrl: "ws://h:4000/ws" });
		m.registerEndpoint({ key: "t", path: "transcriptions", ...passthrough });
		m.connectAll();
		expect(FakeSocket.instances[0].url).toBe("ws://h:4000/ws/transcriptions");
	});

	it("keeps an absolute url as is", () => {
		const m = new WebSocketConnectionManager({ baseUrl: "ws://h:4000/ws" });
		m.registerEndpoint({ key: "t", url: "wss://other/x", ...passthrough });
		m.connectAll();
		expect(FakeSocket.instances[0].url).toBe("wss://other/x");
	});

	it("rejects a duplicate key, a missing url and an unknown endpoint", () => {
		const m = new WebSocketConnectionManager({ baseUrl: "ws://h/ws" });
		m.registerEndpoint({ key: "t", path: "a", ...passthrough });
		expect(() => m.registerEndpoint({ key: "t", path: "a", ...passthrough })).toThrow("already registered");
		expect(() => m.registerEndpoint({ key: "u", ...passthrough })).toThrow("requires either");
		expect(() => m.getConnectionState("nope")).toThrow("not registered");
	});

	it("queues sends until the socket opens, then flushes in order", () => {
		const m = new WebSocketConnectionManager({ baseUrl: "ws://h/ws" });
		m.registerEndpoint({ key: "t", path: "a", ...passthrough });
		m.connectAll();
		m.send("t", "one");
		m.send("t", "two");
		const socket = FakeSocket.instances[0];
		expect(socket.sent).toEqual([]);
		socket.open();
		expect(m.getConnectionState("t")).toBe("open");
		expect(socket.sent).toEqual(["one", "two"]);
		m.send("t", "three");
		expect(socket.sent).toEqual(["one", "two", "three"]);
	});

	it("reports state changes with the endpoint key", () => {
		const onStateChange = vi.fn();
		const m = new WebSocketConnectionManager({ baseUrl: "ws://h/ws", onStateChange });
		m.registerEndpoint({ key: "t", path: "a", ...passthrough });
		m.connectAll();
		FakeSocket.instances[0].open();
		expect(onStateChange).toHaveBeenCalledWith({ key: "t", state: "connecting" });
		expect(onStateChange).toHaveBeenCalledWith({ key: "t", state: "open" });
	});

	it("disconnectAll closes the socket with code 1000 and does not reconnect", () => {
		const m = new WebSocketConnectionManager({ baseUrl: "ws://h/ws" });
		m.registerEndpoint({ key: "t", path: "a", ...passthrough });
		m.connectAll();
		const socket = FakeSocket.instances[0];
		socket.open();
		m.disconnectAll("bye");
		expect(socket.closed).toEqual({ code: 1000, reason: "bye" });
		expect(m.getConnectionState("t")).toBe("closed");
		expect(FakeSocket.instances).toHaveLength(1);
	});

	it("with reconnect disabled, an unexpected close fails the endpoint and never reopens", () => {
		vi.useFakeTimers();
		const onStateChange = vi.fn();
		const m = new WebSocketConnectionManager({ baseUrl: "ws://h/ws", onStateChange });
		m.registerEndpoint({ key: "t", path: "a", reconnect: { enabled: false }, ...passthrough });
		m.connectAll();
		FakeSocket.instances[0].open();
		FakeSocket.instances[0].onclose?.({ code: 1006, reason: "" });
		vi.advanceTimersByTime(60_000);
		vi.useRealTimers();
		expect(m.getConnectionState("t")).toBe("failed");
		expect(onStateChange).toHaveBeenCalledWith({ key: "t", state: "failed" });
		expect(FakeSocket.instances).toHaveLength(1);
	});

	it("reopens after an unexpected close, not after a normal one, and gives up after maxAttempts", () => {
		vi.useFakeTimers();
		const onError = vi.fn();
		const m = new WebSocketConnectionManager({ baseUrl: "ws://h/ws", onError });
		m.registerEndpoint({ key: "t", path: "a", reconnect: { enabled: true, maxAttempts: 2 }, ...passthrough });
		m.connectAll();
		const close = (code: number) => {
			FakeSocket.instances.at(-1)?.onclose?.({ code, reason: "" });
			vi.advanceTimersByTime(60_000);
		};
		FakeSocket.instances[0].open();
		close(1006);
		expect(FakeSocket.instances).toHaveLength(2);
		expect(m.getConnectionState("t")).toBe("reconnecting");
		FakeSocket.instances[1].open();
		expect(m.getConnectionState("t")).toBe("open");

		close(1006);
		close(1006);
		expect(onError).not.toHaveBeenCalled();
		close(1006);
		expect(FakeSocket.instances).toHaveLength(4);
		expect(onError).toHaveBeenCalledTimes(1);
		expect(m.getConnectionState("t")).toBe("failed");

		m.connectAll();
		FakeSocket.instances[4].open();
		close(1000);
		expect(FakeSocket.instances).toHaveLength(5);
		vi.useRealTimers();
	});
});
