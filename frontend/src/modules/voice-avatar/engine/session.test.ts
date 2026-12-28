import { beforeEach, describe, expect, it, type Mock, vi } from "vitest";
import { errorText } from "../libs/call-errors";
import { createCallSession } from "./session";
import type {
	CallEvents,
	CallPorts,
	MicHandlers,
	MicPort,
	PlayerPort,
	ServerMessage,
	SocketHandlers,
	SocketPort,
} from "./types";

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
let micHandlers: MicHandlers;
let pausePlayer: (paused: boolean) => void;
let allowSleep: Mock<() => void>;
let resolveMic: (mic: MicPort) => void;
let rejectMic: (err: Error) => void;
let onChunk: (samples: Float32Array) => void;
let micAllowed: boolean;
let events: {
	onConnect: Mock<CallEvents["onConnect"]>;
	onReconnecting: Mock<CallEvents["onReconnecting"]>;
	onMessage: Mock<CallEvents["onMessage"]>;
	onError: Mock<CallEvents["onError"]>;
};

const fakeMic = () => ({ setEnabled: vi.fn<MicPort["setEnabled"]>(), close: vi.fn<MicPort["close"]>() });
const ready: ServerMessage = { type: "session_ready", session_id: "x", latency_ms: 1 };

function make() {
	const ports: CallPorts = {
		now: () => clock,
		keepAwake: () => allowSleep,
		micAllowed: () => micAllowed,
		openPlayer: (onPaused) => {
			pausePlayer = onPaused;
			return player;
		},
		openSocket: (h) => {
			socketOpens++;
			handlers = h;
			return socket;
		},
		openMic: (h) => {
			micHandlers = h;
			micOpens++;
			onChunk = h.onChunk;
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
	allowSleep = vi.fn();
	micAllowed = false;
	socket = { send: vi.fn<SocketPort["send"]>(), close: vi.fn<SocketPort["close"]>() };
	player = {
		enqueue: vi.fn<PlayerPort["enqueue"]>(),
		level: vi.fn<PlayerPort["level"]>(() => 0.6),
		close: vi.fn<PlayerPort["close"]>(),
	};
	events = {
		onConnect: vi.fn<CallEvents["onConnect"]>(),
		onReconnecting: vi.fn<CallEvents["onReconnecting"]>(),
		onMessage: vi.fn<CallEvents["onMessage"]>(),
		onError: vi.fn<CallEvents["onError"]>(),
	};
});

describe("call session: lifecycle", () => {
	it("goes idle, permission, connecting, live on session_ready, idle", async () => {
		const s = make();
		expect(s.getSnapshot().status).toBe("idle");
		s.start();
		expect(s.getSnapshot().status).toBe("permission");
		expect(events.onConnect).not.toHaveBeenCalled();
		resolveMic(fakeMic());
		await flush();
		expect(events.onConnect).toHaveBeenCalledTimes(1);
		expect(s.getSnapshot().status).toBe("connecting");
		expect(s.getSnapshot().status).toBe("connecting");
		handlers.onMessage(ready);
		expect(s.getSnapshot().status).toBe("live");
		s.stop();
		expect(s.getSnapshot().status).toBe("idle");
		expect(socket.close).toHaveBeenCalledTimes(1);
		expect(player.close).toHaveBeenCalledTimes(1);
	});

	it("skips permission when the mic is already allowed, but still opens it before the socket", async () => {
		micAllowed = true;
		const s = make();
		s.start();
		expect(s.getSnapshot().status).toBe("connecting");
		expect(socketOpens).toBe(0);
		resolveMic(fakeMic());
		await flush();
		expect(socketOpens).toBe(1);
	});

	it("reports a socket close before session_ready as a failed start", async () => {
		await dial();
		handlers.onClose();
		expect(events.onError).toHaveBeenCalledTimes(1);
		expect(errorText(events.onError.mock.calls[0][0], false)).toBe("The call could not start. Try again in a moment.");
	});

	it("reports a socket close mid-call as an unexpected end", async () => {
		const { s } = await dial();
		handlers.onMessage(ready);
		handlers.onClose();
		expect(events.onError).toHaveBeenCalledTimes(1);
		expect(errorText(events.onError.mock.calls[0][0], s.getSnapshot().status === "live")).toBe(
			"The call ended unexpectedly.",
		);
	});

	it("ignores a socket close after stop", async () => {
		const { s } = await dial();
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
		handlers.onMessage(ready);
		return call;
	}

	it("reads the reply level from the player, and 0 with no call", async () => {
		const { s } = await live();
		expect(s.outputLevel.current).toBeCloseTo(0.6, 5);
		s.stop();
		expect(s.outputLevel.current).toBe(0);
	});

	it("sends chunks once the call is live, and writes the level", async () => {
		const { s } = await live();
		onChunk(new Float32Array(64).fill(0.1));
		expect(socket.send).toHaveBeenCalledTimes(1);
		expect(s.level.current).toBeCloseTo(0.4, 5);
	});

	it("does not send before session_ready: the backend cannot read it yet, so it would arrive late", async () => {
		await dial();
		onChunk(new Float32Array(4096).fill(0.2));
		expect(socket.send).not.toHaveBeenCalled();
		handlers.onMessage(ready);
		onChunk(new Float32Array(4096).fill(0.2));
		expect(socket.send).toHaveBeenCalledTimes(1);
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

describe("call session: interruptions", () => {
	it("goes on with another mic when the current one is lost, in the same call", async () => {
		const { s, mic } = await dial();
		handlers.onMessage(ready);
		s.toggleMute();
		micHandlers.onLost();
		expect(mic.close).toHaveBeenCalledTimes(1);
		expect(s.getSnapshot().status).toBe("live");
		const next = fakeMic();
		resolveMic(next);
		await flush();
		expect(next.setEnabled).toHaveBeenCalledWith(false);
		expect(micOpens).toBe(2);
		expect(socketOpens).toBe(1);
	});

	it("reports why when no other mic can be opened", async () => {
		await dial();
		micHandlers.onLost();
		rejectMic(new Error("NotFoundError"));
		await flush();
		expect(events.onError).toHaveBeenCalledWith("NotFoundError");
	});

	it("does not reopen a mic lost after stop", async () => {
		const { s } = await dial();
		s.stop();
		micHandlers.onLost();
		expect(micOpens).toBe(1);
	});

	it("is paused until both the mic and the player run again, and never after stop", async () => {
		const { s } = await dial();
		pausePlayer(true);
		micHandlers.onPaused(true);
		pausePlayer(false);
		expect(s.getSnapshot().audioPaused).toBe(true);
		micHandlers.onPaused(false);
		expect(s.getSnapshot().audioPaused).toBe(false);
		pausePlayer(true);
		s.stop();
		expect(s.getSnapshot().audioPaused).toBe(false);
		pausePlayer(true);
		expect(s.getSnapshot().audioPaused).toBe(false);
	});

	it("lets the screen sleep again when the call stops", async () => {
		const { s } = await dial();
		expect(allowSleep).not.toHaveBeenCalled();
		s.stop();
		expect(allowSleep).toHaveBeenCalledTimes(1);
	});
});

describe("call session: reconnecting", () => {
	it("keeps a live call, sends nothing until session_ready, then goes on", async () => {
		const { s, mic } = await dial();
		handlers.onMessage(ready);
		handlers.onReconnecting();
		expect(s.getSnapshot().status).toBe("reconnecting");
		expect(events.onReconnecting).toHaveBeenCalledTimes(1);
		onChunk(new Float32Array(64).fill(0.1));
		expect(socket.send).not.toHaveBeenCalled();
		expect(s.level.current).toBe(0);
		handlers.onMessage(ready);
		expect(s.getSnapshot().status).toBe("live");
		onChunk(new Float32Array(64).fill(0.1));
		expect(socket.send).toHaveBeenCalledTimes(1);
		expect(mic.close).not.toHaveBeenCalled();
		expect(events.onError).not.toHaveBeenCalled();
	});

	it("fails a call that never went live instead of retrying", async () => {
		await dial();
		handlers.onReconnecting();
		expect(events.onError).toHaveBeenCalledWith("closed");
		expect(events.onReconnecting).not.toHaveBeenCalled();
	});

	it("ends the call when the new socket drops before session_ready", async () => {
		await dial();
		handlers.onMessage(ready);
		handlers.onReconnecting();
		handlers.onReconnecting();
		expect(events.onError).toHaveBeenCalledWith("closed");
	});

	it("ignores a drop after stop", async () => {
		const { s } = await dial();
		handlers.onMessage(ready);
		s.stop();
		handlers.onReconnecting();
		expect(s.getSnapshot().status).toBe("idle");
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
