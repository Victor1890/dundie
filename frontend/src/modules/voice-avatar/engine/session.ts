import { micLevel } from "../libs/mic-level";
import { MicMonitor } from "../libs/mic-monitor";
import type { CallEvents, CallPorts, CallSnapshot, MicHandlers, MicPort, PlayerPort, SocketPort } from "./types";

/**
 * One voice call: socket, microphone and reply player. Plain TypeScript, so it runs without React.
 * Every `start` and `stop` bumps `epoch`; a slow step that finishes late sees a new
 * epoch and discards its result instead of reviving a cancelled call.
 */
export function createCallSession(ports: CallPorts, events: CallEvents) {
	let snapshot: CallSnapshot = { status: "idle", micWarning: null, muted: false, audioPaused: false };
	let epoch = 0;
	let socket: SocketPort | null = null;
	let mic: MicPort | null = null;
	let player: PlayerPort | null = null;
	let allowSleep: (() => void) | null = null;
	const pausedParts = new Set<"mic" | "player">();
	const listeners = new Set<() => void>();
	/** Mic loudness (0..1). Written per chunk, read per frame; never in the snapshot. */
	const level = { current: 0 };

	/** Loudness (0..1) of Eimy's reply as it plays. Computed on read, so it is 0 when she is quiet. */
	const outputLevel = {
		get current() {
			return player?.level() ?? 0;
		},
	};

	const monitor = new MicMonitor((micWarning) => set({ micWarning }));

	function set(patch: Partial<CallSnapshot>) {
		snapshot = { ...snapshot, ...patch };
		for (const listener of listeners) listener();
	}

	function setPaused(part: "mic" | "player", paused: boolean) {
		if (paused) pausedParts.add(part);
		else pausedParts.delete(part);
		set({ audioPaused: pausedParts.size > 0 });
	}

	function start() {
		if (snapshot.status !== "idle") return;
		const mine = ++epoch;
		set({ status: ports.micAllowed() ? "connecting" : "permission" });
		allowSleep = ports.keepAwake();
		player = ports.openPlayer((paused) => {
			if (mine === epoch) setPaused("player", paused);
		});
		// Mic first: the backend takes one call at a time, so an unanswered prompt must not hold it.
		getMic(mine);
	}

	function getMic(mine: number) {
		const handlers: MicHandlers = {
			onChunk: (samples) => {
				monitor.push(samples, ports.now());
				// Only when live: until then the backend cannot read it, and the backlog would delay the whole call.
				const heard = !snapshot.muted && snapshot.status === "live";
				level.current = heard ? micLevel(samples) : 0;
				if (heard) socket?.send(samples.buffer as ArrayBuffer);
			},
			// Unplugged headset: go on with the mic the system picks next. With none left, this ends the call.
			onLost: () => {
				if (mine !== epoch) return;
				mic?.close();
				mic = null;
				level.current = 0;
				setPaused("mic", false);
				getMic(mine);
			},
			onPaused: (paused) => {
				if (mine === epoch) setPaused("mic", paused);
			},
		};
		ports.openMic(handlers).then(
			(opened) => {
				if (mine !== epoch) {
					opened.close();
					return;
				}
				mic = opened;
				opened.setEnabled(!snapshot.muted);
				if (!socket) connect(mine);
			},
			(err: unknown) => {
				if (mine === epoch) events.onError(err instanceof Error ? err.message : "unknown");
			},
		);
	}

	function connect(mine: number) {
		events.onConnect();
		set({ status: "connecting" });
		socket = ports.openSocket({
			onClose: () => {
				if (mine === epoch) events.onError("closed");
			},
			onReconnecting: () => {
				if (mine !== epoch) return;
				// Never live, or dropped again before it was ready: more retries would not help.
				if (snapshot.status !== "live") return events.onError("closed");
				level.current = 0;
				monitor.reset();
				set({ status: "reconnecting" });
				events.onReconnecting();
			},
			onMessage: (message) => {
				if (mine !== epoch) return;
				if (message.type === "audio") return player?.enqueue(message.audio);
				if (message.type === "session_ready") {
					monitor.start(ports.now());
					set({ status: "live" });
				}
				events.onMessage(message);
			},
			onError: (message) => {
				if (mine === epoch) events.onError(message);
			},
		});
	}

	function stop(reason = "Call stopped") {
		epoch++;
		level.current = 0;
		monitor.reset();
		mic?.close();
		mic = null;
		player?.close();
		player = null;
		socket?.close(reason);
		socket = null;
		allowSleep?.();
		allowSleep = null;
		pausedParts.clear();
		if (snapshot.status !== "idle") set({ status: "idle", micWarning: null, audioPaused: false });
	}

	function toggleMute() {
		const muted = !snapshot.muted;
		if (muted) level.current = 0;
		monitor.setMuted(muted, ports.now());
		mic?.setEnabled(!muted);
		set({ muted });
	}

	return {
		start,
		stop,
		toggleMute,
		level: level as { readonly current: number },
		outputLevel: outputLevel as { readonly current: number },
		getSnapshot: () => snapshot,
		subscribe(listener: () => void) {
			listeners.add(listener);
			return () => {
				listeners.delete(listener);
			};
		},
	};
}
