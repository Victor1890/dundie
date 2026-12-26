import { appConfig } from "@/shared/config";
import { AudioPlaybackService } from "../libs/audio-playback";
import { WebSocketConnectionManager } from "../libs/websocket";
import type { CallPorts, MicPort, PlayerPort, ServerMessage, SocketHandlers, SocketPort } from "./types";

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
			if (state === "open") handlers.onOpen();
			else if (state === "closed" || state === "failed") handlers.onClose();
		},
	});
	manager.registerEndpoint<ServerMessage, ArrayBuffer>({
		key: KEY,
		url: `${appConfig.wsUrl}/transcriptions`,
		serializeMessage: (data) => data as unknown as string,
		reconnect: { enabled: false },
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

/** Runs `onAsk` if the browser is about to ask for the mic. Browsers that cannot tell stay quiet. */
async function watchPrompt(onAsk: () => void, isWaiting: () => boolean) {
	const permission = await navigator.permissions?.query({ name: "microphone" }).catch(() => null);
	if (permission?.state === "prompt" && isWaiting()) onAsk();
}

async function openMic(onChunk: (samples: Float32Array) => void, onAsk: () => void): Promise<MicPort> {
	let waiting = true;
	void watchPrompt(onAsk, () => waiting);
	const stream = await navigator.mediaDevices
		.getUserMedia({
			// Auto gain stays off: it can move the system mic level during a call.
			audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: false },
			video: false,
		})
		.catch((err: DOMException) => {
			// The name says what the learner must fix. The message differs per browser.
			throw new Error(err.name, { cause: err });
		})
		.finally(() => {
			waiting = false;
		});
	const context = new AudioContext({ sampleRate: SAMPLE_RATE });
	const release = () => {
		for (const track of stream.getTracks()) track.stop();
		context.close().catch(console.error);
	};

	try {
		await context.audioWorklet.addModule("/worklets/audio-processor.js");
		const node = new AudioWorkletNode(context, "audio-processor");
		node.port.onmessage = (event) => onChunk(new Float32Array(event.data));
		context.createMediaStreamSource(stream).connect(node);
		node.connect(context.destination);

		return {
			setEnabled: (enabled) => {
				const track = stream.getAudioTracks()[0];
				if (track) track.enabled = enabled;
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

function openPlayer(): PlayerPort {
	const player = new AudioPlaybackService();
	return {
		enqueue: (audio) => player.enqueueChunk(audio),
		level: () => player.level,
		close: () => void player.destroy(),
	};
}

export const browserPorts: CallPorts = { openSocket, openMic, openPlayer, now: () => performance.now() };
