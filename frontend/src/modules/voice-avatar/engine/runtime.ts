import { appConfig } from "@/shared/config";
import { AudioPlaybackService } from "../libs/audio-playback";
import { keepAwake } from "../libs/keep-awake";
import { keepRunning } from "../libs/keep-running";
import { WebSocketConnectionManager } from "../libs/websocket";
import type { CallPorts, MicHandlers, MicPort, PlayerPort, ServerMessage, SocketHandlers, SocketPort } from "./types";

const KEY = "transcriptions";
const SAMPLE_RATE = 24000;

async function parseMessage(raw: unknown): Promise<ServerMessage> {
	if (raw instanceof ArrayBuffer) return { type: "audio", audio: raw };
	if (raw instanceof Blob) return JSON.parse(await raw.text());
	return JSON.parse(typeof raw === "string" ? raw : String(raw));
}

function openSocket(handlers: SocketHandlers): SocketPort {
	const manager = new WebSocketConnectionManager({
		onError: ({ key, error }) => {
			console.error(`[WS:${key}]`, error);
			handlers.onError(error.message);
		},
		onStateChange: ({ state }) => {
			if (state === "reconnecting") handlers.onReconnecting();
			if (state === "closed" || state === "failed") handlers.onClose();
		},
	});
	manager.registerEndpoint<ServerMessage, ArrayBuffer>({
		key: KEY,
		url: `${appConfig.wsUrl}/transcriptions`,
		serializeMessage: (data) => data as unknown as string,
		reconnect: { enabled: true },
		parseMessage,
		onMessage: handlers.onMessage,
	});
	manager.connectAll();

	return {
		send: (data) => {
			if (manager.getConnectionState(KEY) === "open") manager.send(KEY, data);
		},
		close: (reason) => {
			manager.disconnectAll(reason);
			manager.destroy();
		},
	};
}

/** Asked once, ahead of the click. The browser keeps its `state` up to date. */
let micPermission: PermissionStatus | undefined;
if (typeof window !== "undefined") {
	navigator.permissions?.query({ name: "microphone" }).then(
		(status) => {
			micPermission = status;
		},
		() => {}, // This browser cannot tell, so we show that we wait.
	);
}

async function openMic({ onChunk, onLost, onPaused }: MicHandlers): Promise<MicPort> {
	// Browsers hide the mic on a plain http:// page. Some in-app browsers never have it.
	if (!navigator.mediaDevices) throw new Error(window.isSecureContext ? "NoMicSupport" : "InsecurePage");
	const stream = await navigator.mediaDevices
		.getUserMedia({
			// Auto gain stays off: it can move the system mic level during a call.
			audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: false },
			video: false,
		})
		.catch((err: DOMException) => {
			// The name says what the learner must fix. The message differs per browser.
			throw new Error(err.name, { cause: err });
		});
	const context = new AudioContext({ sampleRate: SAMPLE_RATE });
	const stopWatching = keepRunning(context, onPaused);
	const [track] = stream.getAudioTracks();
	const release = () => {
		stopWatching();
		track.stop();
		context.close().catch(console.error);
	};

	try {
		await context.audioWorklet.addModule("/worklets/audio-processor.js");
		const node = new AudioWorkletNode(context, "audio-processor");
		node.port.onmessage = (event) => onChunk(new Float32Array(event.data));
		context.createMediaStreamSource(stream).connect(node);
		node.connect(context.destination);
		if (track.readyState === "ended") throw new Error("NotFoundError");
		track.onended = onLost;

		return {
			setEnabled: (enabled) => {
				track.enabled = enabled;
			},
			close: () => {
				node.port.onmessage = null;
				node.disconnect();
				release();
			},
		};
	} catch (err) {
		release();
		throw err;
	}
}

function openPlayer(onPaused: (paused: boolean) => void): PlayerPort {
	const player = new AudioPlaybackService();
	const stopWatching = keepRunning(player.context, onPaused);
	return {
		enqueue: (audio) => player.enqueueChunk(audio),
		level: () => player.level,
		close: () => {
			stopWatching();
			void player.destroy();
		},
	};
}

export const browserPorts: CallPorts = {
	openSocket,
	micAllowed: () => micPermission?.state === "granted",
	openMic,
	openPlayer,
	keepAwake,
	now: () => performance.now(),
};
