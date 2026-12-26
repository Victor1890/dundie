import type { MicWarning } from "../libs/mic-monitor";

/**
 * `connecting` lasts until the server sends `session_ready` (the model takes a few seconds).
 * `permission` interrupts it while the browser asks for the mic.
 */
export type CallStatus = "idle" | "connecting" | "permission" | "live";

export interface Suggestion {
	type: "correction" | "vocabulary" | "tip";
	original: string;
	replacement: string;
	explanation: string;
}

/** Everything the server sends. Binary frames arrive as `audio`. */
export type ServerMessage =
	| { type: "audio"; audio: ArrayBuffer }
	| { type: "full_transcription"; text: string; confidence: number; latency_ms: number }
	| { type: "full_response"; text: string; done: boolean; latency_ms: number }
	| { type: "grammar_insight"; original: string; corrected: string; suggestions: Suggestion[]; latency_ms: number }
	| { type: "assistant_text"; text: string }
	| { type: "speaking"; speaking: boolean }
	| { type: "overloaded"; latency_ms: number }
	| { type: "error"; code: string; message: string; retryable: boolean }
	| { type: "call_warning"; reason: "time_limit" | "silence"; seconds_left: number }
	| { type: "call_warning_cleared" }
	| { type: "call_ended"; reason: "time_limit" | "silence" }
	| { type: "session_ready"; session_id: string; latency_ms: number };

export type TextMessage = Exclude<ServerMessage, { type: "audio" }>;

export interface SocketHandlers {
	onOpen: () => void;
	onClose: () => void;
	onMessage: (message: ServerMessage) => void;
	onError: (message: string) => void;
}

export interface SocketPort {
	send: (data: ArrayBuffer) => void;
	close: (reason: string) => void;
}

export interface PlayerPort {
	enqueue: (audio: ArrayBuffer) => void;
	/** Loudness (0..1) of the reply playing right now. */
	level: () => number;
	close: () => void;
}

export interface MicPort {
	setEnabled: (enabled: boolean) => void;
	close: () => void;
}

/** The only doors to the real runtime. The engine never touches a browser API. */
export interface CallPorts {
	openSocket: (handlers: SocketHandlers) => SocketPort;
	/**
	 * Resolves once the mic is live. `onChunk` gets each block of 24 kHz samples.
	 * `onAsk` runs if the browser has to ask the learner first.
	 */
	openMic: (onChunk: (samples: Float32Array) => void, onAsk: () => void) => Promise<MicPort>;
	/** Starts reply playback. Called from the user's click, so the browser allows audio. */
	openPlayer: () => PlayerPort;
	now: () => number;
}

export interface CallEvents {
	/** Every message except `audio`, which the engine plays itself. */
	onMessage: (message: TextMessage) => void;
	onError: (message: string) => void;
}

export interface CallSnapshot {
	status: CallStatus;
	micWarning: MicWarning;
	muted: boolean;
}
