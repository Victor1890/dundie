import { useEffect, useRef, useState } from "react";
import { MicMonitor, type MicWarning } from "@/modules/voice-avatar/libs/mic-monitor";
import { WebSocketConnectionManager } from "@/modules/voice-avatar/libs/websocket";
import { useVoiceChatStore } from "../store/voiceChat.store";

type WsMessage =
	| {
			type: "audio";
			audio: ArrayBuffer;
	  }
	| {
			type: "full_transcription";
			text: string;
			confidence: number;
			latency_ms: number;
	  }
	| {
			type: "full_response";
			text: string;
			done: boolean;
			latency_ms: number;
	  }
	| {
			type: "grammar_insight";
			original: string;
			corrected: string;
			suggestions: Array<{
				type: "correction" | "vocabulary" | "tip";
				original: string;
				replacement: string;
				explanation: string;
			}>;
			latency_ms: number;
	  }
	| {
			type: "assistant_text";
			text: string;
	  }
	| {
			type: "speaking";
			speaking: boolean;
	  }
	| { type: "overloaded"; latency_ms: number }
	| { type: "error"; code: string; message: string; retryable: boolean }
	| {
			type: "call_warning";
			reason: "time_limit" | "silence";
			seconds_left: number;
	  }
	| { type: "call_warning_cleared" }
	| { type: "call_ended"; reason: "time_limit" | "silence" }
	| {
			type: "session_ready";
			session_id: string;
			latency_ms: number;
	  };

export interface WebSocketStreamOptions {
	onError?: (error: string) => void;
	onTextReceived?: (data: Exclude<WsMessage, { type: "audio" }>) => void;
	playAudioChuck?: (rawAudio: ArrayBuffer) => void;
}

const WS_BASE_URL = import.meta.env.DD_WS_BASE_URL ?? "ws://localhost:4000/ws";

export function useWebSocketStream(options: WebSocketStreamOptions = {}): {
	isListening: boolean;
	isConnected: boolean;
	isSupported: boolean;
	micWarning: MicWarning;
} {
	const { onError, onTextReceived, playAudioChuck } = options;

	const wasCallActiveRef = useRef<boolean>(false);
	const audioContextRef = useRef<AudioContext | null>(null);
	const mediaStreamRef = useRef<MediaStream | null>(null);
	const workletNodeRef = useRef<AudioWorkletNode | null>(null);
	const websocketManagerRef = useRef<WebSocketConnectionManager | null>(null);

	const [isConnected, setIsConnected] = useState<boolean>(false);
	const [micWarning, setMicWarning] = useState<MicWarning>(null);
	const isMutedRef = useRef(false);
	const micMonitorRef = useRef<MicMonitor>(new MicMonitor(setMicWarning));

	const { isMuted, isCallActive, isListening, setIsListening, sessionId } = useVoiceChatStore();

	const ensureWebSocketManager = (): WebSocketConnectionManager => {
		if (websocketManagerRef.current) {
			return websocketManagerRef.current;
		}

		if (!sessionId) {
			throw new Error("No session ID available for WebSocket connection");
		}

		const wsUrl = `${WS_BASE_URL}/transcriptions?session_id=${sessionId}`;

		const manager = new WebSocketConnectionManager({
			onError: ({ key, error }) => {
				console.error(`[WS:${key}]`, error);
				onError?.(error.message);
			},
			onStateChange: ({ state }) => {
				if (state === "open") {
					setIsConnected(true);
					setIsListening(true);
				} else if (state === "closed") {
					setIsConnected(false);
					setIsListening(false);
				}
			},
		});

		manager.registerEndpoint<string>({
			key: "transcriptions",
			url: wsUrl,
			serializeMessage: (msg: any) => msg,
			parseMessage: async (rawData: unknown) => {
				if (rawData instanceof ArrayBuffer) {
					return { type: "audio", audio: rawData };
				}

				if (rawData instanceof Blob) {
					const text = await rawData.text();
					return JSON.parse(text);
				}

				const text = typeof rawData === "string" ? rawData : String(rawData);
				return JSON.parse(text);
			},
			onOpen: () => {
				console.log("[WS:transcriptions] connected");
			},
			onClose: (event) => {
				console.log(`[WS:transcriptions] closed code=${event.code} reason=${event.reason || "n/a"}`);
			},
			// @ts-ignore
			onMessage: (data: WsMessage) => {
				if (data.type === "audio") {
					return playAudioChuck?.(data.audio);
				}
				if (data.type === "session_ready") {
					micMonitorRef.current.start(performance.now());
				}
				onTextReceived?.(data);
			},
		});

		manager.connectAll();

		websocketManagerRef.current = manager;
		return manager;
	};

	const startStream = async () => {
		// Prevent double-start
		if (audioContextRef.current) return;

		try {
			// 1. Acquire microphone
			const stream = await navigator.mediaDevices.getUserMedia({
				audio: {
					echoCancellation: true,
					noiseSuppression: true,
					autoGainControl: true,
				},
				video: false,
			});
			mediaStreamRef.current = stream;

			// 2. Setup AudioContext and AudioWorklet
			// Use 24kHz sample rate
			// @ts-ignore
			const audioContext = new (window.AudioContext || window.webkitAudioContext)({
				sampleRate: 24000,
			});
			audioContextRef.current = audioContext;

			await audioContext.audioWorklet.addModule("/worklets/audio-processor.js");

			const source = audioContext.createMediaStreamSource(stream);
			const workletNode = new AudioWorkletNode(audioContext, "audio-processor");
			workletNodeRef.current = workletNode;

			workletNode.port.onmessage = (event) => {
				micMonitorRef.current.push(new Float32Array(event.data), performance.now());
				if (isMutedRef.current) return;

				const manager = websocketManagerRef.current;
				if (manager && manager.getConnectionState("transcriptions") === "open") {
					manager.send("transcriptions", event.data);
				}
			};

			source.connect(workletNode);
			workletNode.connect(audioContext.destination);
		} catch (err) {
			const message = err instanceof Error ? err.message : "unknown";
			console.error("[useWebSocketStream] startStream error:", err);
			onError?.(message);
		}
	};

	const stopStream = (): void => {
		micMonitorRef.current.reset();
		if (workletNodeRef.current) {
			workletNodeRef.current.disconnect();
			workletNodeRef.current = null;
		}

		if (audioContextRef.current) {
			audioContextRef.current.close().catch(console.error);
			audioContextRef.current = null;
		}

		if (mediaStreamRef.current) {
			for (const track of mediaStreamRef.current.getTracks()) {
				track.stop();
			}
			mediaStreamRef.current = null;
		}

		setIsConnected(false);
		setIsListening(false);
	};

	const stopWebSocket = (reason = "Stopping stream"): void => {
		if (websocketManagerRef.current) {
			websocketManagerRef.current.disconnectAll(reason);
			websocketManagerRef.current.destroy();
			websocketManagerRef.current = null;
		}
	};

	useEffect(() => {
		const becameActive = isCallActive && !wasCallActiveRef.current;

		if (becameActive) {
			console.log("[useWebSocketStream] new session started");
		}

		if (isCallActive) {
			ensureWebSocketManager();
		} else {
			stopWebSocket("Call inactive");
		}

		wasCallActiveRef.current = isCallActive;

		return () => {
			if (!isCallActive) {
				wasCallActiveRef.current = false;
			}
			stopWebSocket("Component unmount / call cleanup");
		};
	}, [isCallActive, sessionId]);

	useEffect(() => {
		if (isCallActive) {
			startStream().catch((err: unknown) => {
				const message = err instanceof Error ? err.message : "unknown";
				onError?.(message);
			});
			return;
		}

		stopStream();
	}, [isCallActive]);

	useEffect(() => {
		isMutedRef.current = isMuted;
		micMonitorRef.current.setMuted(isMuted, performance.now());
		if (!mediaStreamRef.current) return;
		const audioTrack = mediaStreamRef.current.getAudioTracks()[0];
		if (audioTrack) {
			audioTrack.enabled = !isMuted;
		}
	}, [isMuted]);

	useEffect(() => {
		return () => {
			stopStream();
		};
	}, []);

	const isSupported =
		typeof window !== "undefined" &&
		!!navigator.mediaDevices &&
		// @ts-ignore
		!!(window.AudioContext || window.webkitAudioContext) &&
		!!AudioWorkletNode;

	return { isListening, isConnected, isSupported, micWarning };
}
