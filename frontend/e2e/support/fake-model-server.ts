import { readFileSync } from "node:fs";
import { createServer as createHttpServer, type IncomingMessage, type ServerResponse } from "node:http";
import { createServer, type Server, type Socket } from "node:net";
import path from "node:path";
import { fileURLToPath } from "node:url";
import {
	AUDIO,
	AUDIO_BYTES,
	AUDIO_SAMPLES,
	BUSY,
	createFrameParser,
	END,
	ERROR,
	encodeFrame,
	floatsToBuffer,
	READY,
	rms,
	START,
	TEXT,
} from "./frames";

export type ScenarioName = "normal" | "busy" | "error" | "drop" | "ready-delay" | "down";
export type Scenario = { name: ScenarioName; afterFrames?: number; delayMs?: number };

const NAMES: ScenarioName[] = ["normal", "busy", "error", "drop", "ready-delay", "down"];
const DEFAULT_AFTER_FRAMES = 5;
const DEFAULT_READY_DELAY_MS = 3000;

// Emma script, counted in input frames after READY. Edit fixtures/emma-reply.json.
const REPLY: { words: string[]; startDelayFrames: number; wordSpacingFrames: number; toneAmplitude: number } =
	JSON.parse(
		readFileSync(path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../fixtures/emma-reply.json"), "utf8"),
	);
const TONE_FRAMES = 25; // 2 s of tone
const TONE_HZ = 440;
const SAMPLE_RATE = 24_000;

function emmaFrame(n: number): { audio: Buffer; word?: string } {
	const samples = new Float32Array(AUDIO_SAMPLES);
	const k = n - REPLY.startDelayFrames;
	const speaking = k >= 0 && k < TONE_FRAMES;
	if (speaking) {
		for (let i = 0; i < AUDIO_SAMPLES; i++) {
			samples[i] = REPLY.toneAmplitude * Math.sin((2 * Math.PI * TONE_HZ * (k * AUDIO_SAMPLES + i)) / SAMPLE_RATE);
		}
	}
	const word = speaking && k % REPLY.wordSpacingFrames === 0 ? REPLY.words[k / REPLY.wordSpacingFrames] : undefined;
	return { audio: floatsToBuffer(samples), word };
}

export type FakeModelServer = { close(): Promise<void> };

export async function startFakeModelServer(
	opts: {
		port?: number;
		controlPort?: number;
		/** Extra control routes. Return true when the request is handled. */
		onRequest?: (req: IncomingMessage, res: ServerResponse) => boolean;
	} = {},
): Promise<FakeModelServer> {
	const port = opts.port ?? 4100;
	const controlPort = opts.controlPort ?? 4101;

	let scenario: Scenario = { name: "normal" };
	let stats = { audioFrames: 0, maxRms: 0 };
	let slot: Socket | null = null;
	const sockets = new Set<Socket>();

	const listen = (srv: Server) =>
		new Promise<void>((resolve, reject) => {
			srv.once("error", reject);
			srv.listen(port, "127.0.0.1", resolve);
		});

	function serveCall(sock: Socket) {
		const parser = createFrameParser();
		let started = false;
		let step = 0;
		let readyTimer: NodeJS.Timeout | undefined;
		const frameLimit = scenario.afterFrames ?? DEFAULT_AFTER_FRAMES;

		const fail = (message: string) => sock.end(encodeFrame(ERROR, message));
		sock.on("close", () => clearTimeout(readyTimer));

		sock.on("data", (chunk: Buffer) => {
			const frames = parser.push(chunk);
			if (!frames) return sock.destroy();
			for (const f of frames) {
				if (sock.destroyed) return;
				if (f.type === END) return sock.end();
				if (f.type === START) {
					if (started) continue;
					started = true;
					let voice: unknown;
					try {
						voice = JSON.parse(f.payload.toString("utf8")).voice;
					} catch {}
					if (typeof voice !== "string" || !/^[A-Za-z0-9]{1,32}$/.test(voice)) {
						return fail("start: bad or missing voice");
					}
					const delay = scenario.name === "ready-delay" ? (scenario.delayMs ?? DEFAULT_READY_DELAY_MS) : 0;
					readyTimer = setTimeout(() => sock.write(encodeFrame(READY)), delay);
				} else if (f.type === AUDIO) {
					if (f.payload.length !== AUDIO_BYTES) return fail("audio: expected one 1920-sample float32 frame");
					stats.audioFrames++;
					stats.maxRms = Math.max(stats.maxRms, rms(f.payload));
					if (scenario.name === "drop" && stats.audioFrames >= frameLimit) return sock.destroy();
					if (scenario.name === "error" && stats.audioFrames >= frameLimit) return fail("fake model error");
					const out = emmaFrame(step++);
					sock.write(encodeFrame(AUDIO, out.audio));
					if (out.word) sock.write(encodeFrame(TEXT, out.word));
				}
			}
		});
	}

	let model = createServer(onConnect);
	function onConnect(sock: Socket) {
		sockets.add(sock);
		sock.on("error", () => {});
		sock.on("close", () => {
			sockets.delete(sock);
			if (slot === sock) slot = null; // free the slot on EOF at once
		});
		if (slot || scenario.name === "busy") return void sock.end(encodeFrame(BUSY));
		slot = sock;
		serveCall(sock);
	}

	const closeModel = () =>
		new Promise<void>((resolve) => {
			model.close(() => resolve());
			for (const s of sockets) s.destroy();
		});

	await listen(model);

	const control = createHttpServer((req, res) => {
		const send = (code: number, body: unknown = {}) => {
			res.writeHead(code, { "content-type": "application/json" });
			res.end(JSON.stringify(body));
		};
		const reset = async () => {
			scenario = { name: "normal" };
			stats = { audioFrames: 0, maxRms: 0 };
			if (!model.listening) {
				model = createServer(onConnect);
				await listen(model);
			}
		};
		if (opts.onRequest?.(req, res)) return;
		if (req.method === "GET" && req.url === "/stats") return send(200, stats);
		if (req.method === "POST" && req.url === "/reset") return void reset().then(() => send(200, scenario));
		if (req.method === "POST" && req.url === "/scenario") {
			let raw = "";
			req.on("data", (c) => {
				raw += c;
			});
			req.on("end", async () => {
				let next: Scenario;
				try {
					next = JSON.parse(raw);
				} catch {
					return send(400, { error: "bad json" });
				}
				if (!NAMES.includes(next.name)) return send(400, { error: "unknown scenario" });
				await reset();
				scenario = next;
				if (next.name === "down") await closeModel();
				send(200, scenario);
			});
			return;
		}
		send(404);
	});
	await new Promise<void>((resolve, reject) => {
		control.once("error", reject);
		control.listen(controlPort, "127.0.0.1", resolve);
	});

	return {
		async close() {
			await new Promise<void>((resolve) => {
				control.close(() => resolve());
				control.closeAllConnections();
			});
			if (model.listening) await closeModel();
			else for (const s of sockets) s.destroy();
		},
	};
}
