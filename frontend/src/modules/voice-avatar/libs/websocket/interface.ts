export type WebSocketConnectionState =
  | "idle"
  | "connecting"
  | "open"
  | "reconnecting"
  | "closing"
  | "closed"
  | "failed";

export type WebSocketMessageFormat = "json" | "text" | "binary";

export type WebSocketOutboundPayload =
  | string
  | ArrayBuffer
  | ArrayBufferView
  | Blob;

export interface WebSocketReconnectConfig {
  enabled?: boolean;
  initialBackoffMs?: number;
  maxBackoffMs?: number;
  maxAttempts?: number;
  jitter?: "none" | "full";
  stopRetryCloseCodes?: number[];
}

export interface WebSocketQueueConfig {
  maxSize?: number;
  dropStrategy?: "oldest" | "newest";
}

export interface WebSocketEndpointConfig<
  TInboundMessage = unknown,
  TOutboundMessage = unknown,
> {
  key: string;
  path?: string;
  url?: string;
  protocols?: string | string[];
  messageFormat?: WebSocketMessageFormat;
  binaryType?: BinaryType;
  reconnect?: WebSocketReconnectConfig;
  queue?: WebSocketQueueConfig;
  parseMessage?: (
    rawData: unknown,
  ) => Promise<TInboundMessage> | TInboundMessage;
  serializeMessage?: (message: TOutboundMessage) => WebSocketOutboundPayload;
  onMessage?: (message: TInboundMessage) => void;
  onOpen?: () => void;
  onClose?: (event: CloseEvent) => void;
  onError?: (error: Error) => void;
  onStateChange?: (state: WebSocketConnectionState) => void;
}

export interface WebSocketStateChangeEvent {
  key: string;
  state: WebSocketConnectionState;
}

export interface WebSocketManagerOptions {
  baseUrl?: string;
  onStateChange?: (event: WebSocketStateChangeEvent) => void;
  onError?: (event: { key: string; error: Error }) => void;
}

export interface ResolvedWebSocketEndpointConfig<
  TInboundMessage = unknown,
  TOutboundMessage = unknown,
> {
  key: string;
  url: string;
  protocols?: string | string[];
  messageFormat: WebSocketMessageFormat;
  binaryType: BinaryType;
  reconnect: {
    enabled: boolean;
    initialBackoffMs: number;
    maxBackoffMs: number;
    maxAttempts: number;
    jitter: "none" | "full";
    stopRetryCloseCodes: number[];
  };
  queue: {
    maxSize: number;
    dropStrategy: "oldest" | "newest";
  };
  parseMessage?: (
    rawData: unknown,
  ) => Promise<TInboundMessage> | TInboundMessage;
  serializeMessage?: (message: TOutboundMessage) => WebSocketOutboundPayload;
  onMessage?: (message: TInboundMessage) => void;
  onOpen?: () => void;
  onClose?: (event: CloseEvent) => void;
  onError?: (error: Error) => void;
  onStateChange?: (state: WebSocketConnectionState) => void;
}
