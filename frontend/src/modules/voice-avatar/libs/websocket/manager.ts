import { isAbsoluteWebSocketUrl } from "@/modules/utils/functions/url";
import { WebSocketEndpointClient } from "./client";
import type {
  WebSocketConnectionState,
  WebSocketEndpointConfig,
  WebSocketManagerOptions,
} from "./interface";
import { joinWebSocketUrl } from "@/modules/utils";

const DEFAULT_WEBSOCKET_BASE_URL =
  process.env.NEXT_PUBLIC_WEBSOCKET_BASE_URL ?? "ws://localhost:4000/ws";

const DEFAULT_RECONNECT_INITIAL_BACKOFF_MS = 500;
const DEFAULT_RECONNECT_MAX_BACKOFF_MS = 8000;
const DEFAULT_RECONNECT_MAX_ATTEMPTS = 10;
const DEFAULT_QUEUE_MAX_SIZE = 200;
const DEFAULT_STOP_RETRY_CLOSE_CODES = [1000, 1008];

export class WebSocketConnectionManager {
  private readonly _clients = new Map<
    string,
    WebSocketEndpointClient<unknown, unknown>
  >();

  constructor(private readonly _options: WebSocketManagerOptions = {}) {}

  registerEndpoint<TInboundMessage = unknown, TOutboundMessage = unknown>(
    config: WebSocketEndpointConfig<TInboundMessage, TOutboundMessage>,
  ): void {
    if (this._clients.has(config.key)) {
      throw new Error(`Endpoint '${config.key}' is already registered.`);
    }

    const resolvedConfig = this._resolveEndpointConfig(config);
    const endpointClient = new WebSocketEndpointClient<
      TInboundMessage,
      TOutboundMessage
    >(resolvedConfig);

    this._clients.set(
      config.key,
      endpointClient as WebSocketEndpointClient<unknown, unknown>,
    );
  }

  unregisterEndpoint(key: string): void {
    const client = this._getClient(key);
    client.destroy();
    this._clients.delete(key);
  }

  connect(key: string): void {
    this._getClient(key).connect();
  }

  connectAll(): void {
    for (const client of this._clients.values()) {
      client.connect();
    }
  }

  disconnect(key: string, reason?: string): void {
    this._getClient(key).disconnect(reason);
  }

  disconnectAll(reason?: string): void {
    for (const client of this._clients.values()) {
      client.disconnect(reason);
    }
  }

  send<TOutboundMessage = unknown>(
    key: string,
    message: TOutboundMessage,
  ): void {
    this._getClient<unknown, TOutboundMessage>(key).send(message);
  }

  getConnectionState(key: string): WebSocketConnectionState {
    return this._getClient(key).state;
  }

  getAllConnectionStates(): Record<string, WebSocketConnectionState> {
    const states: Record<string, WebSocketConnectionState> = {};

    for (const [key, client] of this._clients.entries()) {
      states[key] = client.state;
    }

    return states;
  }

  destroy(): void {
    for (const client of this._clients.values()) {
      client.destroy();
    }

    this._clients.clear();
  }

  private _getClient<TInboundMessage = unknown, TOutboundMessage = unknown>(
    key: string,
  ): WebSocketEndpointClient<TInboundMessage, TOutboundMessage> {
    const client = this._clients.get(key);

    if (!client) {
      throw new Error(`Endpoint '${key}' is not registered.`);
    }

    return client as WebSocketEndpointClient<TInboundMessage, TOutboundMessage>;
  }

  private _resolveEndpointConfig<
    TInboundMessage = unknown,
    TOutboundMessage = unknown,
  >(config: WebSocketEndpointConfig<TInboundMessage, TOutboundMessage>) {
    const resolvedUrl = this._resolveEndpointUrl(config);

    return {
      key: config.key,
      url: resolvedUrl,
      protocols: config.protocols,
      messageFormat: config.messageFormat ?? "json",
      binaryType: config.binaryType ?? "arraybuffer",
      reconnect: {
        enabled: config.reconnect?.enabled ?? true,
        initialBackoffMs:
          config.reconnect?.initialBackoffMs ??
          DEFAULT_RECONNECT_INITIAL_BACKOFF_MS,
        maxBackoffMs:
          config.reconnect?.maxBackoffMs ?? DEFAULT_RECONNECT_MAX_BACKOFF_MS,
        maxAttempts:
          config.reconnect?.maxAttempts ?? DEFAULT_RECONNECT_MAX_ATTEMPTS,
        jitter: config.reconnect?.jitter ?? "full",
        stopRetryCloseCodes:
          config.reconnect?.stopRetryCloseCodes ??
          DEFAULT_STOP_RETRY_CLOSE_CODES,
      },
      queue: {
        maxSize: config.queue?.maxSize ?? DEFAULT_QUEUE_MAX_SIZE,
        dropStrategy: config.queue?.dropStrategy ?? "oldest",
      },
      parseMessage: config.parseMessage,
      serializeMessage: config.serializeMessage,
      onMessage: config.onMessage,
      onOpen: config.onOpen,
      onClose: config.onClose,
      onError: (error: Error) => {
        config.onError?.(error);
        this._options.onError?.({ key: config.key, error });
      },
      onStateChange: (state: WebSocketConnectionState) => {
        config.onStateChange?.(state);
        this._options.onStateChange?.({ key: config.key, state });
      },
    };
  }

  private _resolveEndpointUrl<
    TInboundMessage = unknown,
    TOutboundMessage = unknown,
  >(config: WebSocketEndpointConfig<TInboundMessage, TOutboundMessage>) {
    console.log("config: ", config);

    if (config.url) {
      if (isAbsoluteWebSocketUrl(config.url)) {
        return config.url;
      }

      return joinWebSocketUrl(
        this._options.baseUrl ?? DEFAULT_WEBSOCKET_BASE_URL,
        config.url,
      );
    }

    if (config.path) {
      const url = joinWebSocketUrl(
        this._options.baseUrl ?? DEFAULT_WEBSOCKET_BASE_URL,
        config.path,
      );

      return url;
    }

    throw new Error(
      `Endpoint '${config.key}' requires either a full 'url' or a relative 'path'.`,
    );
  }
}
