import {
  ResolvedWebSocketEndpointConfig,
  WebSocketConnectionState,
  WebSocketOutboundPayload,
} from "./interface";

export class WebSocketEndpointClient<
  TInboundMessage = unknown,
  TOutboundMessage = unknown,
> {
  private _socket: WebSocket | null = null;
  private _state: WebSocketConnectionState = "idle";
  private _queue: WebSocketOutboundPayload[] = [];
  private _reconnectAttempts = 0;
  private _reconnectTimer: ReturnType<typeof setTimeout> | null = null;
  private _isManualClose = false;
  private _isDestroyed = false;

  constructor(
    private readonly _config: ResolvedWebSocketEndpointConfig<
      TInboundMessage,
      TOutboundMessage
    >,
  ) {}

  get state(): WebSocketConnectionState {
    return this._state;
  }

  connect(): void {
    if (this._isDestroyed) {
      return;
    }

    if (
      this._socket &&
      (this._socket.readyState === WebSocket.OPEN ||
        this._socket.readyState === WebSocket.CONNECTING)
    ) {
      return;
    }

    if (typeof WebSocket === "undefined") {
      this._emitError(
        new Error("WebSocket API is not available in this runtime."),
      );
      this._setState("failed");
      return;
    }

    this._isManualClose = false;
    this._openSocket();
  }

  disconnect(reason = "Manual disconnect"): void {
    this._isManualClose = true;
    this._clearReconnectTimer();

    if (
      this._socket &&
      (this._socket.readyState === WebSocket.OPEN ||
        this._socket.readyState === WebSocket.CONNECTING)
    ) {
      this._setState("closing");
      this._detachSocketHandlers(this._socket);
      this._socket.close(1000, reason);
    }

    this._socket = null;
    this._reconnectAttempts = 0;
    this._setState("closed");
  }

  destroy(): void {
    if (this._isDestroyed) {
      return;
    }

    this._isDestroyed = true;
    this.disconnect("Endpoint destroyed");
    this._queue = [];
  }

  send(message: TOutboundMessage): void {
    const payload = this._serializeMessage(message);

    if (this._socket && this._socket.readyState === WebSocket.OPEN) {
      this._socket.send(payload);
      return;
    }

    this._enqueuePayload(payload);
  }

  private _openSocket(): void {
    if (this._isDestroyed) {
      return;
    }

    this._setState(this._reconnectAttempts > 0 ? "reconnecting" : "connecting");

    const socket = this._config.protocols
      ? new WebSocket(this._config.url, this._config.protocols)
      : new WebSocket(this._config.url);

    socket.binaryType = this._config.binaryType;
    this._socket = socket;

    socket.onopen = () => {
      this._reconnectAttempts = 0;
      this._setState("open");
      this._flushQueue();
      this._config.onOpen?.();
    };

    socket.onmessage = (event: MessageEvent) => {
      void this._handleInboundMessage(event.data);
    };

    socket.onerror = () => {
      this._emitError(
        new Error(`WebSocket error on endpoint '${this._config.key}'.`),
      );
    };

    socket.onclose = (event: CloseEvent) => {
      this._socket = null;
      this._config.onClose?.(event);

      if (this._isDestroyed || this._isManualClose) {
        this._setState("closed");
        return;
      }

      if (!this._shouldReconnect(event.code)) {
        this._setState("failed");
        return;
      }

      if (this._reconnectAttempts >= this._config.reconnect.maxAttempts) {
        this._emitError(
          new Error(
            `Max reconnect attempts reached for endpoint '${this._config.key}'.`,
          ),
        );
        this._setState("failed");
        return;
      }

      const delayMs = this._computeReconnectDelay(this._reconnectAttempts);
      this._reconnectAttempts += 1;
      this._setState("reconnecting");

      this._reconnectTimer = setTimeout(() => {
        this._reconnectTimer = null;

        if (!this._isDestroyed && !this._isManualClose) {
          this._openSocket();
        }
      }, delayMs);
    };
  }

  private async _handleInboundMessage(rawData: unknown): Promise<void> {
    try {
      const message = await this._parseInboundMessage(rawData);
      this._config.onMessage?.(message);
    } catch (error) {
      const normalizedError =
        error instanceof Error
          ? error
          : new Error(
              `Unknown message parsing error on '${this._config.key}'.`,
            );
      this._emitError(normalizedError);
    }
  }

  private async _parseInboundMessage(
    rawData: unknown,
  ): Promise<TInboundMessage> {
    if (this._config.parseMessage) {
      return this._config.parseMessage(rawData);
    }

    switch (this._config.messageFormat) {
      case "json": {
        const text = await this._toText(rawData);
        return JSON.parse(text) as TInboundMessage;
      }
      case "text": {
        return (await this._toText(rawData)) as TInboundMessage;
      }
      case "binary": {
        return (await this._toBinary(rawData)) as TInboundMessage;
      }
      default:
        throw new Error(
          `Unsupported message format '${this._config.messageFormat}'.`,
        );
    }
  }

  private _serializeMessage(
    message: TOutboundMessage,
  ): WebSocketOutboundPayload {
    if (this._config.serializeMessage) {
      return this._config.serializeMessage(message);
    }

    switch (this._config.messageFormat) {
      case "json": {
        if (typeof message === "string") {
          return message;
        }

        return JSON.stringify(message);
      }
      case "text": {
        if (typeof message === "string") {
          return message;
        }

        return JSON.stringify(message);
      }
      case "binary": {
        if (
          message instanceof ArrayBuffer ||
          message instanceof Blob ||
          ArrayBuffer.isView(message)
        ) {
          return message;
        }

        throw new Error(
          `Binary endpoint '${this._config.key}' expects ArrayBuffer, Blob, or ArrayBufferView payloads.`,
        );
      }
      default:
        throw new Error(
          `Unsupported message format '${this._config.messageFormat}'.`,
        );
    }
  }

  private _enqueuePayload(payload: WebSocketOutboundPayload): void {
    if (this._queue.length >= this._config.queue.maxSize) {
      if (this._config.queue.dropStrategy === "oldest") {
        this._queue.shift();
      } else {
        return;
      }
    }

    this._queue.push(payload);
  }

  private _flushQueue(): void {
    if (!this._socket || this._socket.readyState !== WebSocket.OPEN) {
      return;
    }

    while (
      this._queue.length > 0 &&
      this._socket.readyState === WebSocket.OPEN
    ) {
      const payload = this._queue.shift();
      if (!payload) {
        break;
      }

      this._socket.send(payload);
    }
  }

  private _shouldReconnect(closeCode: number): boolean {
    const reconnectConfig = this._config.reconnect;

    if (!reconnectConfig.enabled) {
      return false;
    }

    if (reconnectConfig.stopRetryCloseCodes.includes(closeCode)) {
      return false;
    }

    return true;
  }

  private _computeReconnectDelay(attempt: number): number {
    const reconnectConfig = this._config.reconnect;
    const baseDelay = Math.min(
      reconnectConfig.initialBackoffMs * 2 ** attempt,
      reconnectConfig.maxBackoffMs,
    );

    if (reconnectConfig.jitter === "full") {
      return Math.floor(Math.random() * baseDelay);
    }

    return baseDelay;
  }

  private _clearReconnectTimer(): void {
    if (this._reconnectTimer !== null) {
      clearTimeout(this._reconnectTimer);
      this._reconnectTimer = null;
    }
  }

  private _detachSocketHandlers(socket: WebSocket): void {
    socket.onopen = null;
    socket.onclose = null;
    socket.onerror = null;
    socket.onmessage = null;
  }

  private _setState(nextState: WebSocketConnectionState): void {
    if (this._state === nextState) {
      return;
    }

    this._state = nextState;
    this._config.onStateChange?.(nextState);
  }

  private _emitError(error: Error): void {
    this._config.onError?.(error);
  }

  private async _toText(rawData: unknown): Promise<string> {
    if (typeof rawData === "string") {
      return rawData;
    }

    if (rawData instanceof Blob) {
      return rawData.text();
    }

    if (rawData instanceof ArrayBuffer) {
      return new TextDecoder().decode(rawData);
    }

    if (ArrayBuffer.isView(rawData)) {
      const view = new Uint8Array(
        rawData.buffer,
        rawData.byteOffset,
        rawData.byteLength,
      );

      return new TextDecoder().decode(view);
    }

    throw new Error(
      `Endpoint '${this._config.key}' received unsupported text payload '${typeof rawData}'.`,
    );
  }

  private async _toBinary(rawData: unknown): Promise<ArrayBuffer> {
    if (rawData instanceof ArrayBuffer) {
      return rawData;
    }

    if (rawData instanceof Blob) {
      return rawData.arrayBuffer();
    }

    if (ArrayBuffer.isView(rawData)) {
      const view = new Uint8Array(
        rawData.buffer,
        rawData.byteOffset,
        rawData.byteLength,
      );

      return view.slice().buffer;
    }

    throw new Error(
      `Endpoint '${this._config.key}' received unsupported binary payload '${typeof rawData}'.`,
    );
  }
}
