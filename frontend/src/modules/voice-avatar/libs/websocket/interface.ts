/**
 * Lifecycle states emitted by a websocket endpoint.
 */
export type WebSocketConnectionState =
	| "idle"
	| "connecting"
	| "open"
	| "reconnecting"
	| "closing"
	| "closed"
	| "failed";

/**
 * Wire format expected for inbound messages.
 */
export type WebSocketMessageFormat = "json" | "text" | "binary";

/**
 * Supported payload types for outbound websocket messages.
 */
export type WebSocketOutboundPayload =
	| string
	| ArrayBuffer
	| ArrayBufferView
	| Blob;

/**
 * Controls reconnection behavior after unexpected socket closure.
 */
export interface WebSocketReconnectConfig {
	/** Enables retry attempts when the connection closes unexpectedly. Defaults to true. */
	enabled?: boolean;
	/** Initial delay before the first retry in milliseconds. Defaults to 500. */
	initialBackoffMs?: number;
	/** Maximum retry delay cap in milliseconds. Defaults to 10_000. */
	maxBackoffMs?: number;
	/** Maximum retry attempts before transitioning to failed state. Defaults to Infinity. */
	maxAttempts?: number;
	/**
	 * Backoff jitter mode.
	 * - "none": deterministic delay.
	 * - "full": random delay between 0 and computed backoff.
	 * Defaults to "full".
	 */
	jitter?: "none" | "full";
	/** Close event codes that should stop retries immediately. */
	stopRetryCloseCodes?: number[];
}

/**
 * Controls how outbound messages are buffered while the socket is unavailable.
 */
export interface WebSocketQueueConfig {
	/** Maximum queued outbound messages before dropping. Defaults to 200. */
	maxSize?: number;
	/**
	 * Overflow behavior when queue is full.
	 * - "oldest": remove oldest queued message.
	 * - "newest": reject newest message.
	 * Defaults to "oldest".
	 */
	dropStrategy?: "oldest" | "newest";
}

/**
 * Endpoint configuration used when registering a socket with the manager.
 *
 * @example
 * const endpoint: WebSocketEndpointConfig<{ text: string }, { type: "ping" }> = {
 * 	key: "transcription",
 * 	path: "/ws/transcription",
 * 	messageFormat: "json",
 * 	reconnect: { enabled: true, initialBackoffMs: 500, maxAttempts: 10 },
 * 	queue: { maxSize: 100, dropStrategy: "oldest" },
 * 	parseMessage: (raw) => raw as { text: string },
 * 	serializeMessage: (message) => JSON.stringify(message),
 * 	onMessage: (message) => console.info(message.text),
 * };
 */
export interface WebSocketEndpointConfig<
	TInboundMessage = unknown,
	TOutboundMessage = unknown,
> {
	/** Stable endpoint identifier used by the connection manager. */
	key: string;
	/** Relative websocket path appended to manager baseUrl when url is not provided. */
	path?: string;
	/** Absolute websocket URL that overrides baseUrl + path resolution. */
	url?: string;
	/** Optional websocket subprotocol(s) forwarded to the WebSocket constructor. */
	protocols?: string | string[];
	/** Inbound wire format parser mode. Defaults to "json". */
	messageFormat?: WebSocketMessageFormat;
	/** Browser binary frame type for inbound data. Defaults to "arraybuffer". */
	binaryType?: BinaryType;
	/** Reconnection policy for this endpoint. */
	reconnect?: WebSocketReconnectConfig;
	/** Outbound buffering policy for this endpoint. */
	queue?: WebSocketQueueConfig;
	/**
	 * Optional custom inbound parser.
	 * Use this for schema validation or transforming raw payloads before onMessage.
	 */
	parseMessage?: (
		rawData: unknown,
	) => Promise<TInboundMessage> | TInboundMessage;
	/** Optional custom serializer for outbound messages. */
	serializeMessage?: (message: TOutboundMessage) => WebSocketOutboundPayload;
	/** Called after payload parsing completes successfully. */
	onMessage?: (message: TInboundMessage) => void;
	/** Called when the websocket transitions to open. */
	onOpen?: () => void;
	/** Called when the websocket closes, including close code and reason details. */
	onClose?: (event: CloseEvent) => void;
	/** Called when transport or parsing errors occur for this endpoint. */
	onError?: (error: Error) => void;
	/** Called whenever this endpoint state changes. */
	onStateChange?: (state: WebSocketConnectionState) => void;
}

/** Event payload emitted by manager-level state change hooks. */
export interface WebSocketStateChangeEvent {
	/** Endpoint key that produced the new state. */
	key: string;
	/** Latest connection state for this endpoint. */
	state: WebSocketConnectionState;
}

/**
 * Global options for constructing the websocket connection manager.
 *
 * @example
 * const managerOptions: WebSocketManagerOptions = {
 * 	baseUrl: "wss://api.example.com",
 * 	onStateChange: ({ key, state }) => console.info(key, state),
 * 	onError: ({ key, error }) => console.error(`WebSocket ${key} failed`, error),
 * };
 */
export interface WebSocketManagerOptions {
	/** Base websocket URL used to resolve endpoint path values. */
	baseUrl?: string;
	/** Global observer for endpoint state transitions. */
	onStateChange?: (event: WebSocketStateChangeEvent) => void;
	/** Global observer for endpoint-level errors. */
	onError?: (event: { key: string; error: Error }) => void;
}

/**
 * Internal, fully-resolved endpoint config consumed by the endpoint client.
 */
export interface ResolvedWebSocketEndpointConfig<
	TInboundMessage = unknown,
	TOutboundMessage = unknown,
> {
	/** Stable endpoint identifier used by the manager registry. */
	key: string;
	/** Final absolute websocket URL after resolution. */
	url: string;
	/** Optional websocket subprotocol(s). */
	protocols?: string | string[];
	/** Final inbound wire format parser mode. */
	messageFormat: WebSocketMessageFormat;
	/** Final binary frame type for inbound data. */
	binaryType: BinaryType;
	/** Final normalized reconnect policy values. */
	reconnect: {
		/** Whether retries are enabled. */
		enabled: boolean;
		/** Initial retry delay in milliseconds. */
		initialBackoffMs: number;
		/** Maximum retry delay cap in milliseconds. */
		maxBackoffMs: number;
		/** Maximum retry attempts before failing permanently. */
		maxAttempts: number;
		/** Selected backoff jitter mode. */
		jitter: "none" | "full";
		/** Close codes that skip retry flow. */
		stopRetryCloseCodes: number[];
	};
	/** Final normalized outbound queue policy values. */
	queue: {
		/** Maximum outbound messages retained while disconnected. */
		maxSize: number;
		/** Queue overflow handling strategy. */
		dropStrategy: "oldest" | "newest";
	};
	/** Final custom parser passed through from endpoint config. */
	parseMessage?: (
		rawData: unknown,
	) => Promise<TInboundMessage> | TInboundMessage;
	/** Final custom serializer passed through from endpoint config. */
	serializeMessage?: (message: TOutboundMessage) => WebSocketOutboundPayload;
	/** Final message callback passed through from endpoint config. */
	onMessage?: (message: TInboundMessage) => void;
	/** Final open callback passed through from endpoint config. */
	onOpen?: () => void;
	/** Final close callback passed through from endpoint config. */
	onClose?: (event: CloseEvent) => void;
	/** Final error callback passed through from endpoint config. */
	onError?: (error: Error) => void;
	/** Final state callback passed through from endpoint config. */
	onStateChange?: (state: WebSocketConnectionState) => void;
}
