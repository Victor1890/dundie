import { useEffect, useRef, useState } from "react";
import { WebSocketConnectionManager } from "@/modules/voice-avatar/libs/websocket";
import { useVoiceChatStore } from "../store/voiceChat.store";

type WsMessage =
	| {
			type: "audio";
			audio: ArrayBuffer;
	  }
	| {
			type: "full_transcription" | "full_response" | "chunk_response" | "partial_transcription";
      text: string;
			confidence: number;
	  }
	| {
			type: "interrupted";
	  };

export interface WebSocketStreamOptions {
	onError?: (error: string) => void;
	onTextReceived?: (data: Exclude<WsMessage, { type: "audio" }>) => void;
	playAudioChuck?: (rawAudio: ArrayBuffer) => void;
}

// Replace static constant with a generator
const SESSION_ID_KEY = `voice_${crypto.randomUUID()}`;

export function useWebSocketStream(options: WebSocketStreamOptions = {}): {
	isListening: boolean;
	isConnected: boolean;
	isSupported: boolean;
} {
	const { onError, onTextReceived, playAudioChuck } = options;

	const wasCallActiveRef = useRef<boolean>(false);
	const audioContextRef = useRef<AudioContext | null>(null);
	const mediaStreamRef = useRef<MediaStream | null>(null);
	const workletNodeRef = useRef<AudioWorkletNode | null>(null);
	const websocketManagerRef = useRef<WebSocketConnectionManager | null>(null);

	const [isConnected, setIsConnected] = useState<boolean>(false);

	const { isMuted, isCallActive, isListening, setIsListening } = useVoiceChatStore();

	const ensureWebSocketManager = (): WebSocketConnectionManager => {
		if (websocketManagerRef.current) {
			return websocketManagerRef.current;
		}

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
			path: `/transcriptions/${SESSION_ID_KEY}`,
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
				console.log(`[WS:transcriptions] connected session=${SESSION_ID_KEY}`);
			},
			onClose: (event) => {
				console.log(
					`[WS:transcriptions] closed code=${event.code} reason=${event.reason || "n/a"} session=${SESSION_ID_KEY}`,
				);
			},
			// @ts-ignore
			onMessage: (data: WsMessage) => {
				if (data.type === "audio") {
					return playAudioChuck?.(data.audio);
				}
				onTextReceived?.(data);
			},
		});

		// manager.registerEndpoint<ArrayBuffer>({
		// 	key: "audio",
		// 	path: `/audio/${SESSION_ID_KEY}`,
		// 	parseMessage: (msg: any) => msg, // Identity serializer since we're sending raw Int16Array buffers
		// 	onOpen: () => {
		// 		console.log(`[WS:audio] connected session=${SESSION_ID_KEY}`);
		// 	},
		// 	onClose: (event) => {
		// 		console.log(`[WS:audio] closed code=${event.code} reason=${event.reason || "n/a"} session=${SESSION_ID_KEY}`);
		// 	},
		// 	// @ts-ignore
		// 	onMessage: (data: ArrayBuffer) => {
		// 		console.log("[WS:audio] received audio message", data);
		// 	},
		// });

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
				// console.log("AudioWorkletNode received message:", event.data);
				if (isMuted) return;

				const manager = websocketManagerRef.current;
				if (manager && manager.getConnectionState("transcriptions") === "open") {
					// event.data is the Int16Array buffer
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
			console.log(`[useWebSocketStream] new session=${SESSION_ID_KEY}`);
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
	}, [isCallActive]);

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

	return { isListening, isConnected, isSupported };
}
