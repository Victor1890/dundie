import { InboundMessage, OutboundMessage } from "./interface";

const WS_URL =
  process.env.NEXT_PUBLIC_WEBSOCKET_URL ??
  "ws://localhost:4000/ws/webrtc-signaling";

const INITIAL_BACKOFF_MS = 500;
const MAX_BACKOFF_MS = 8000;
const MAX_RECONNECT_ATTEMPTS = 10;

export class SignalingService {
  private _ws: WebSocket | null = null;
  private _drainQueue: string[] = [];
  private _reconnectAttempts = 0;
  private _reconnectTimer: ReturnType<typeof setTimeout> | null = null;
  private _isClosed = false;

  constructor(private readonly onMessage: (msg: InboundMessage) => void) {}

  connect(): void {
    this._isClosed = false;
    this._openSocket();
  }

  disconnect(): void {
    this._isClosed = true;

    if (this._reconnectTimer !== null) {
      clearTimeout(this._reconnectTimer);
      this._reconnectTimer = null;
    }

    if (this._ws) {
      // Remove event handlers before closing to prevent reconnect
      this._ws.onclose = null;
      this._ws.onerror = null;
      this._ws.onmessage = null;
      this._ws.onopen = null;
      this._ws.close();
      this._ws = null;
    }

    this._drainQueue = [];
    this._reconnectAttempts = 0;
  }

  send(msg: OutboundMessage): void {
    const payload = JSON.stringify(msg);

    if (this._ws && this._ws.readyState === WebSocket.OPEN) {
      this._ws.send(payload);
    } else {
      this._drainQueue.push(payload);
    }
  }

  private _openSocket(): void {
    const ws = new WebSocket(WS_URL);
    this._ws = ws;

    ws.onopen = () => {
      this._reconnectAttempts = 0;

      // Drain any queued messages
      for (const payload of this._drainQueue) {
        ws.send(payload);
      }
      this._drainQueue = [];
    };

    ws.onmessage = (event: MessageEvent) => {
      try {
        const msg = JSON.parse(event.data as string) as InboundMessage;
        console.log("[SignalingService] Received message:", msg);
        this.onMessage(msg);
      } catch (err) {
        console.error("[SignalingService] Failed to parse message:", err);
      }
    };

    ws.onerror = (event) => {
      console.error("[SignalingService] WebSocket error:", event);
    };

    ws.onclose = () => {
      this._ws = null;

      if (this._isClosed) return;
      if (this._reconnectAttempts >= MAX_RECONNECT_ATTEMPTS) {
        console.error(
          "[SignalingService] Max reconnect attempts reached. Giving up.",
        );
        return;
      }

      const delay = Math.min(
        INITIAL_BACKOFF_MS * 2 ** this._reconnectAttempts,
        MAX_BACKOFF_MS,
      );
      this._reconnectAttempts += 1;

      this._reconnectTimer = setTimeout(() => {
        this._reconnectTimer = null;
        if (!this._isClosed) {
          this._openSocket();
        }
      }, delay);
    };
  }
}

// ---------------------------------------------------------------------------
// Factory
// ---------------------------------------------------------------------------

export function createSignalingService(
  onMessage: (msg: InboundMessage) => void,
): SignalingService {
  return new SignalingService(onMessage);
}
