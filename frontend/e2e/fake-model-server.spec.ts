import { connect, type Socket } from "node:net";
import { expect, test } from "@playwright/test";
import { type FakeModelServer, startFakeModelServer } from "./support/fake-model-server";
import {
	AUDIO,
	AUDIO_BYTES,
	BUSY,
	createFrameParser,
	ERROR,
	encodeFrame,
	type Frame,
	READY,
	rms,
	START,
	TEXT,
} from "./support/frames";

const CONTROL = "http://127.0.0.1:4101";
let server: FakeModelServer;

test.beforeAll(async () => {
	server = await startFakeModelServer();
});
test.afterAll(() => server.close());
test.beforeEach(() => fetch(`${CONTROL}/reset`, { method: "POST" }));

const scenario = (body: object) => fetch(`${CONTROL}/scenario`, { method: "POST", body: JSON.stringify(body) });
const stats = async () => (await (await fetch(`${CONTROL}/stats`)).json()) as { audioFrames: number; maxRms: number };

class Client {
	frames: Frame[] = [];
	closed: Promise<void>;
	private sock: Socket;
	private waiters: (() => void)[] = [];
	constructor(sock: Socket) {
		this.sock = sock;
		const parser = createFrameParser();
		sock.on("data", (c: Buffer) => {
			this.frames.push(...(parser.push(c) ?? []));
			for (const w of this.waiters.splice(0)) w();
		});
		sock.on("error", () => {});
		this.closed = new Promise((r) => sock.on("close", () => r()));
	}
	static open(): Promise<Client> {
		return new Promise((resolve, reject) => {
			const s = connect(4100, "127.0.0.1");
			s.once("error", reject);
			s.once("connect", () => resolve(new Client(s)));
		});
	}
	send(type: number, payload?: Buffer | string) {
		this.sock.write(encodeFrame(type, payload));
	}
	async until(pred: (f: Frame[]) => boolean, ms = 5000) {
		const end = Date.now() + ms;
		while (!pred(this.frames)) {
			if (Date.now() > end) throw new Error(`timeout; got types ${this.frames.map((f) => f.type)}`);
			await new Promise<void>((r) => {
				this.waiters.push(r);
				setTimeout(r, 50);
			});
		}
	}
	async start() {
		this.send(START, JSON.stringify({ voice: "VARF0", prompt: "" }));
		await this.until((f) => f.some((x) => x.type === READY));
	}
	pump(n: number) {
		for (let i = 0; i < n; i++) this.send(AUDIO, Buffer.alloc(AUDIO_BYTES));
	}
	close() {
		this.sock.destroy();
	}
}

test("normal: READY, AUDIO reply with tone, TEXT words, then silence", async () => {
	const c = await Client.open();
	await c.start();
	c.pump(40);
	await c.until((f) => f.filter((x) => x.type === AUDIO).length >= 40);
	const audio = c.frames.filter((f) => f.type === AUDIO);
	expect(audio[0].payload.length).toBe(AUDIO_BYTES);
	expect(Math.max(...audio.map((f) => rms(f.payload)))).toBeGreaterThan(0.01);
	expect(c.frames.filter((f) => f.type === TEXT).map((f) => f.payload.toString())).toEqual([
		" Hello",
		" I",
		" am",
		" Emma",
	]);
	expect(rms(audio.at(-1)?.payload ?? Buffer.alloc(0))).toBe(0);
	c.close();
});

test("busy: second connection gets BUSY at once; slot frees on EOF", async () => {
	const first = await Client.open();
	const second = await Client.open();
	await second.until((f) => f.length > 0, 200);
	expect(second.frames[0].type).toBe(BUSY);
	first.close();
	await first.closed;
	await expect
		.poll(async () => {
			const c = await Client.open();
			await new Promise((r) => setTimeout(r, 200));
			const got = c.frames.length;
			c.close();
			return got;
		})
		.toBe(0);
});

test("idle probe connect gets no frame within 200 ms", async () => {
	const c = await Client.open();
	await new Promise((r) => setTimeout(r, 250));
	expect(c.frames).toHaveLength(0);
	c.close();
});

test("error: ERROR frame after N frames, then close; stats count frames", async () => {
	await scenario({ name: "error", afterFrames: 3 });
	const c = await Client.open();
	await c.start();
	c.pump(5);
	await c.until((f) => f.some((x) => x.type === ERROR));
	await c.closed;
	expect((await stats()).audioFrames).toBe(3);
});

test("drop: socket closes after N frames with no ERROR", async () => {
	await scenario({ name: "drop", afterFrames: 2 });
	const c = await Client.open();
	await c.start();
	c.pump(4);
	await c.closed;
	expect(c.frames.some((f) => f.type === ERROR)).toBe(false);
});

test("down: connect refused until reset", async () => {
	await scenario({ name: "down" });
	await expect(Client.open()).rejects.toThrow(/ECONNREFUSED/);
	await fetch(`${CONTROL}/reset`, { method: "POST" });
	(await Client.open()).close();
});

test("ready-delay: READY waits delayMs", async () => {
	await scenario({ name: "ready-delay", delayMs: 400 });
	const c = await Client.open();
	const t0 = Date.now();
	await c.start();
	expect(Date.now() - t0).toBeGreaterThanOrEqual(350);
	c.close();
});

test("stats: counts AUDIO frames and max RMS", async () => {
	const c = await Client.open();
	await c.start();
	c.pump(4);
	await c.until((f) => f.filter((x) => x.type === AUDIO).length >= 4);
	expect(await stats()).toEqual({ audioFrames: 4, maxRms: 0 });
	c.close();
});
