import type { MicWarning } from "../libs/mic-monitor";

/**
 * `permission` lasts until the mic is open, and is skipped when the learner already allowed it.
 * `connecting` lasts until the server sends `session_ready` (the model takes a few seconds).
 * `reconnecting` is a live call that lost its socket. It lasts until the next `session_ready`.
 */
export type CallStatus = "idle" | "permission" | "connecting" | "live" | "reconnecting";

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
	| { type: "call_warning"; seconds_left: number }
	| { type: "call_warning_cleared" }
	| { type: "call_ended" }
	| { type: "session_ready"; session_id: string; latency_ms: number };

export type TextMessage = Exclude<ServerMessage, { type: "audio" }>;

export interface SocketHandlers {
	/** Closed for good. */
	onClose: () => void;
	/** The socket dropped, and a new one is on its way. */
	onReconnecting: () => void;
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

export interface MicHandlers {
	/** Each block of 24 kHz samples. */
	onChunk: (samples: Float32Array) => void;
	/** The mic stopped for good: unplugged, or no longer allowed. */
	onLost: () => void;
	onPaused: (paused: boolean) => void;
}

export interface MicPort {
	setEnabled: (enabled: boolean) => void;
	close: () => void;
}

/** The only doors to the real runtime. The engine never touches a browser API. */
export interface CallPorts {
	openSocket: (handlers: SocketHandlers) => SocketPort;
	/** The browser will not ask for the mic. False when it cannot tell. */
	micAllowed: () => boolean;
	/** Resolves once the mic is live. */
	openMic: (handlers: MicHandlers) => Promise<MicPort>;
	/** Starts reply playback. Called from the user's click, so the browser allows audio. */
	openPlayer: (onPaused: (paused: boolean) => void) => PlayerPort;
	/** Keeps the screen on. Returns a function that lets it sleep again. */
	keepAwake: () => () => void;
	now: () => number;
}

export interface CallEvents {
	/** The mic is open and the call starts connecting. */
	onConnect: () => void;
	/** A live call lost its socket. The server starts a new conversation on the next one. */
	onReconnecting: () => void;
	/** Every message except `audio`, which the engine plays itself. */
	onMessage: (message: TextMessage) => void;
	onError: (message: string) => void;
}

export interface CallSnapshot {
	status: CallStatus;
	micWarning: MicWarning;
	muted: boolean;
	/** The system paused the sound, such as for a phone call, and it has not come back yet. */
	audioPaused: boolean;
}
