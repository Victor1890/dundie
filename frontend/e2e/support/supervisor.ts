import { type ChildProcess, spawn } from "node:child_process";
import { mkdtempSync, rmSync } from "node:fs";
import { createConnection } from "node:net";
import { tmpdir } from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { type FakeModelServer, startFakeModelServer } from "./fake-model-server";
import type { Limits } from "./profiles";

const BACKEND_DIR = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../../backend");
const BACKEND_PORT = 4000;
const HEALTH_TIMEOUT_MS = 60_000;

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

const portOpen = (port: number) =>
	new Promise<boolean>((resolve) => {
		const s = createConnection(port, "127.0.0.1");
		s.once("connect", () => {
			s.destroy();
			resolve(true);
		});
		s.once("error", () => resolve(false));
	});

export type Supervisor = { close(): Promise<void> };

export async function startSupervisor(): Promise<Supervisor> {
	const hfHome = mkdtempSync(path.join(tmpdir(), "dundie-e2e-hf-"));
	let child: ChildProcess | null = null;
	let limits: Limits | null = null;
	let queue: Promise<unknown> = Promise.resolve();
	const serial = <T>(fn: () => Promise<T>): Promise<T> => {
		const run = queue.then(fn, fn);
		queue = run.catch(() => {});
		return run;
	};

	const killGroup = (signal: NodeJS.Signals) => {
		try {
			if (child?.pid) process.kill(-child.pid, signal);
		} catch {}
	};

	async function stop() {
		const c = child;
		child = null;
		limits = null;
		if (!c) return;
		const exited = new Promise<void>((r) => (c.exitCode !== null || c.signalCode ? r() : c.once("exit", () => r())));
		const pid = c.pid;
		const signal = (s: NodeJS.Signals) => {
			try {
				if (pid) process.kill(-pid, s);
			} catch {}
		};
		signal("SIGTERM");
		await Promise.race([exited, sleep(5000)]);
		signal("SIGKILL"); // sweep stragglers in the group
		const end = Date.now() + 5000;
		while ((await portOpen(BACKEND_PORT)) && Date.now() < end) await sleep(100);
	}

	async function start(next: Limits) {
		const c = spawn("uv", ["run", "python", "-m", "app"], {
			cwd: BACKEND_DIR,
			detached: true, // own process group so one signal reaches uv's python child
			stdio: "ignore",
			env: {
				...process.env,
				DUPLEX_PORT: "4100",
				CALL_TIME_LIMIT_S: String(next.time_limit),
				CALL_SILENCE_LIMIT_S: String(next.silence_limit),
				HF_HUB_OFFLINE: "1",
				HF_HOME: hfHome, // empty: Whisper fails fast instead of downloading
			},
		});
		child = c;
		limits = next;
		let gone = false;
		c.once("exit", () => (gone = true));
		const end = Date.now() + HEALTH_TIMEOUT_MS;
		while (Date.now() < end) {
			if (gone) throw new Error("backend exited before /health answered");
			try {
				if ((await fetch(`http://127.0.0.1:${BACKEND_PORT}/health`)).ok) return;
			} catch {}
			await sleep(250);
		}
		await stop();
		throw new Error("backend /health timed out");
	}

	const status = () =>
		child && limits && child.exitCode === null ? { running: true, pid: child.pid, ...limits } : { running: false };

	const readJson = (req: import("node:http").IncomingMessage) =>
		new Promise<unknown>((resolve, reject) => {
			let raw = "";
			req.on("data", (c) => {
				raw += c;
			});
			req.on("end", () => {
				try {
					resolve(JSON.parse(raw));
				} catch (e) {
					reject(e);
				}
			});
		});

	const isLimits = (v: unknown): v is Limits =>
		typeof v === "object" &&
		v !== null &&
		typeof (v as Limits).time_limit === "number" &&
		typeof (v as Limits).silence_limit === "number";

	const fake: FakeModelServer = await startFakeModelServer({
		onRequest(req, res) {
			if (!req.url?.startsWith("/backend")) return false;
			const send = (code: number, body: unknown) => {
				res.writeHead(code, { "content-type": "application/json" });
				res.end(JSON.stringify(body));
			};
			const fail = (e: unknown) => send(500, { error: String(e) });
			if (req.method === "GET" && req.url === "/backend") send(200, status());
			else if (req.method === "POST" && req.url === "/backend/kill") serial(stop).then(() => send(200, status()), fail);
			else if (req.method === "POST" && req.url === "/backend") {
				readJson(req).then(
					(body) => {
						if (!isLimits(body)) return send(400, { error: "need {time_limit, silence_limit}" });
						const same = limits?.time_limit === body.time_limit && limits.silence_limit === body.silence_limit;
						serial(async () => {
							const alive = same && child !== null && child.exitCode === null;
							if (!alive) {
								await stop();
								await start(body);
							}
							return !alive;
						}).then((restarted) => send(200, { ...status(), restarted }), fail);
					},
					() => send(400, { error: "bad json" }),
				);
			} else send(404, {});
			return true;
		},
	});

	const onExit = () => killGroup("SIGKILL");
	process.on("exit", onExit);

	return {
		async close() {
			process.off("exit", onExit);
			await serial(stop);
			await fake.close();
			rmSync(hfHome, { recursive: true, force: true });
		},
	};
}
