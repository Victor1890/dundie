import { beforeEach, describe, expect, it, type Mock, vi } from "vitest";
import { errorText } from "../libs/call-errors";
import { createCallSession } from "./session";
import type { CallEvents, CallPorts, MicPort, PlayerPort, ServerMessage, SocketHandlers, SocketPort } from "./types";

let clock: number;
let handlers: SocketHandlers;
let socket: { send: Mock<SocketPort["send"]>; close: Mock<SocketPort["close"]> };
let player: {
	enqueue: Mock<PlayerPort["enqueue"]>;
	level: Mock<PlayerPort["level"]>;
	close: Mock<PlayerPort["close"]>;
};
let micOpens: number;
let socketOpens: number;
let askMic: () => void;
let resolveMic: (mic: MicPort) => void;
let rejectMic: (err: Error) => void;
let onChunk: (samples: Float32Array) => void;
let events: { onMessage: Mock<CallEvents["onMessage"]>; onError: Mock<CallEvents["onError"]> };

const fakeMic = () => ({ setEnabled: vi.fn<MicPort["setEnabled"]>(), close: vi.fn<MicPort["close"]>() });
const ready: ServerMessage = { type: "session_ready", session_id: "x", latency_ms: 1 };

function make() {
	const ports: CallPorts = {
		now: () => clock,
		openPlayer: () => player,
		openSocket: (h) => {
			socketOpens++;
			handlers = h;
			return socket;
		},
		openMic: (cb, onAsk) => {
			askMic = onAsk;
			micOpens++;
			onChunk = cb;
			return new Promise<MicPort>((res, rej) => {
				resolveMic = res;
				rejectMic = rej;
			});
		},
	};
	return createCallSession(ports, events);
}

const flush = () => new Promise((r) => setTimeout(r, 0));

/** Start a call and allow the mic, so the socket opens. */
async function dial() {
	const s = make();
	s.start();
	const mic = fakeMic();
	resolveMic(mic);
	await flush();
	return { s, mic };
}

beforeEach(() => {
	clock = 0;
	micOpens = 0;
	socketOpens = 0;
	socket = { send: vi.fn<SocketPort["send"]>(), close: vi.fn<SocketPort["close"]>() };
	player = {
		enqueue: vi.fn<PlayerPort["enqueue"]>(),
		level: vi.fn<PlayerPort["level"]>(() => 0.6),
		close: vi.fn<PlayerPort["close"]>(),
	};
	events = { onMessage: vi.fn<CallEvents["onMessage"]>(), onError: vi.fn<CallEvents["onError"]>() };
});

describe("call session: lifecycle", () => {
	it("goes idle, connecting, permission, connecting, live on session_ready, idle", async () => {
		const s = make();
		expect(s.getSnapshot().status).toBe("idle");
		s.start();
		expect(s.getSnapshot().status).toBe("connecting");
		askMic();
		expect(s.getSnapshot().status).toBe("permission");
		resolveMic(fakeMic());
		await flush();
		expect(s.getSnapshot().status).toBe("connecting");
		handlers.onOpen();
		expect(s.getSnapshot().status).toBe("connecting");
		handlers.onMessage(ready);
		expect(s.getSnapshot().status).toBe("live");
		s.stop();
		expect(s.getSnapshot().status).toBe("idle");
		expect(socket.close).toHaveBeenCalledTimes(1);
		expect(player.close).toHaveBeenCalledTimes(1);
	});

	it("reports a socket close before session_ready as a failed start", async () => {
		await dial();
		handlers.onClose();
		expect(events.onError).toHaveBeenCalledTimes(1);
		expect(errorText(events.onError.mock.calls[0][0], false)).toBe("The call could not start. Try again in a moment.");
	});

	it("reports a socket close mid-call as an unexpected end", async () => {
		const { s } = await dial();
		handlers.onOpen();
		handlers.onMessage(ready);
		handlers.onClose();
		expect(events.onError).toHaveBeenCalledTimes(1);
		expect(errorText(events.onError.mock.calls[0][0], s.getSnapshot().status === "live")).toBe(
			"The call ended unexpectedly.",
		);
	});

	it("ignores a socket close after stop", async () => {
		const { s } = await dial();
		handlers.onOpen();
		s.stop();
		handlers.onClose();
		expect(events.onError).not.toHaveBeenCalled();
	});

	it("opens one mic and one socket when start is called twice", async () => {
		const s = make();
		s.start();
		s.start();
		resolveMic(fakeMic());
		await flush();
		expect(micOpens).toBe(1);
		expect(socketOpens).toBe(1);
	});

	it("notifies subscribers on change and stops after unsubscribe", () => {
		const s = make();
		const listener = vi.fn();
		const off = s.subscribe(listener);
		s.start();
		expect(listener).toHaveBeenCalled();
		off();
		listener.mockClear();
		s.stop();
		expect(listener).not.toHaveBeenCalled();
	});
});

describe("call session: late results from a cancelled call", () => {
	it("ignores a late mic prompt after stop", () => {
		const s = make();
		s.start();
		s.stop();
		askMic();
		expect(s.getSnapshot().status).toBe("idle");
	});

	it("closes a mic that finishes opening after stop", async () => {
		const s = make();
		s.start();
		s.stop();
		const mic = fakeMic();
		resolveMic(mic);
		await flush();
		expect(mic.close).toHaveBeenCalledTimes(1);
	});

	it("closes the old mic, not the new call's, when stop and start overlap", async () => {
		const s = make();
		s.start();
		const first = resolveMic;
		s.stop();
		s.start();
		const old = fakeMic();
		first(old);
		await flush();
		expect(old.close).toHaveBeenCalledTimes(1);
		const current = fakeMic();
		resolveMic(current);
		await flush();
		expect(current.close).not.toHaveBeenCalled();
	});

	it("drops a mic error that arrives after stop", async () => {
		const s = make();
		s.start();
		const reject = rejectMic;
		s.stop();
		reject(new Error("denied"));
		await flush();
		expect(events.onError).not.toHaveBeenCalled();
		expect(s.getSnapshot().status).toBe("idle");
	});

	it("drops socket events that arrive after stop", async () => {
		const { s } = await dial();
		s.stop();
		handlers.onMessage(ready);
		handlers.onMessage({ type: "speaking", speaking: true });
		expect(events.onMessage).not.toHaveBeenCalled();
		expect(s.getSnapshot().status).toBe("idle");
	});

	it("does not connect until the mic is allowed, or when the learner gives up first", async () => {
		const s = make();
		s.start();
		await flush();
		expect(socketOpens).toBe(0);
		s.stop();
		resolveMic(fakeMic());
		await flush();
		expect(socketOpens).toBe(0);
		expect(s.getSnapshot().status).toBe("idle");
	});

	it("reports a mic error of the current call", async () => {
		const s = make();
		s.start();
		rejectMic(new Error("denied"));
		await flush();
		expect(events.onError).toHaveBeenCalledWith("denied");
	});
});

describe("call session: audio path", () => {
	async function live() {
		const call = await dial();
		handlers.onOpen();
		return call;
	}

	it("reads the reply level from the player, and 0 with no call", async () => {
		const { s } = await live();
		expect(s.outputLevel.current).toBeCloseTo(0.6, 5);
		s.stop();
		expect(s.outputLevel.current).toBe(0);
	});

	it("sends chunks once the socket is open, and writes the level", async () => {
		const { s } = await live();
		onChunk(new Float32Array(64).fill(0.1));
		expect(socket.send).toHaveBeenCalledTimes(1);
		expect(s.level.current).toBeCloseTo(0.4, 5);
	});

	it("does not send before the socket opens", async () => {
		await dial();
		onChunk(new Float32Array(64).fill(0.1));
		expect(socket.send).not.toHaveBeenCalled();
	});

	it("muting disables the mic, zeroes the level and stops sending", async () => {
		const { s, mic } = await live();
		s.toggleMute();
		expect(s.getSnapshot().muted).toBe(true);
		expect(mic.setEnabled).toHaveBeenLastCalledWith(false);
		onChunk(new Float32Array(64).fill(0.1));
		expect(socket.send).not.toHaveBeenCalled();
		expect(s.level.current).toBe(0);
		s.toggleMute();
		expect(mic.setEnabled).toHaveBeenLastCalledWith(true);
	});

	it("applies a mute set before the mic finished opening, and keeps it across calls", async () => {
		const s = make();
		s.toggleMute();
		s.start();
		const mic = fakeMic();
		resolveMic(mic);
		await flush();
		expect(mic.setEnabled).toHaveBeenCalledWith(false);
		s.stop();
		expect(s.getSnapshot().muted).toBe(true);
	});

	it("stop closes the mic and zeroes the level", async () => {
		const { s, mic } = await live();
		onChunk(new Float32Array(64).fill(0.1));
		s.stop();
		expect(mic.close).toHaveBeenCalledTimes(1);
		expect(s.level.current).toBe(0);
	});

	it("plays audio frames itself and does not forward them", async () => {
		await dial();
		const audio = new ArrayBuffer(8);
		handlers.onMessage({ type: "audio", audio });
		expect(player.enqueue).toHaveBeenCalledWith(audio);
		expect(events.onMessage).not.toHaveBeenCalled();
	});
});

describe("call session: messages and mic warning", () => {
	it("forwards text messages", async () => {
		await dial();
		const msg: ServerMessage = { type: "assistant_text", text: "hi" };
		handlers.onMessage(msg);
		expect(events.onMessage).toHaveBeenCalledWith(msg);
	});

	it("warns about a silent mic only after session_ready, using the injected clock", async () => {
		const { s } = await dial();
		handlers.onOpen();
		clock = 30_000;
		onChunk(new Float32Array(64));
		expect(s.getSnapshot().micWarning).toBeNull();
		handlers.onMessage(ready);
		clock = 60_000;
		onChunk(new Float32Array(64));
		expect(s.getSnapshot().micWarning).not.toBeNull();
		s.stop();
		expect(s.getSnapshot().micWarning).toBeNull();
	});
});
