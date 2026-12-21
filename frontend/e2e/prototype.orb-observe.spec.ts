// PROTOTYPE, throwaway. Answers wayfinder ticket "how a test observes the Orb". Never merged.
import { CallScreen } from "./pages/call-screen";
import { expect, test } from "./support/test";

const CONTROL = "http://127.0.0.1:4101";
test.beforeEach(() => fetch(`${CONTROL}/reset`, { method: "POST" }));

type Probe = {
	labels: { t: number; label: string }[];
	ctxStates: { t: number; state: string }[];
	analyserMax: number;
	analyserCalls: number;
};

function installProbe() {
	const p: Probe = { labels: [], ctxStates: [], analyserMax: 0, analyserCalls: 0 };
	(window as unknown as { __probe: Probe }).__probe = p;
	const t0 = performance.now();
	const rec = () => {
		const el = document.querySelector('[role="img"][aria-label^="Dundie avatar"]');
		const label = el?.getAttribute("aria-label") ?? "";
		const last = p.labels[p.labels.length - 1];
		if (label && label !== last?.label) p.labels.push({ t: Math.round(performance.now() - t0), label });
		requestAnimationFrame(rec);
	};
	requestAnimationFrame(rec);
	const Ctx = window.AudioContext;
	const ctxs: AudioContext[] = [];
	window.AudioContext = class extends Ctx {
		constructor(o?: AudioContextOptions) {
			super(o);
			ctxs.push(this);
		}
	} as typeof AudioContext;
	setInterval(() => {
		for (const c of ctxs) {
			const last = p.ctxStates[p.ctxStates.length - 1];
			if (c.state !== last?.state) p.ctxStates.push({ t: Math.round(performance.now() - t0), state: c.state });
		}
	}, 50);
	const proto = AnalyserNode.prototype;
	for (const k of ["getByteTimeDomainData", "getFloatTimeDomainData"] as const) {
		const orig = proto[k] as (a: never) => void;
		(proto as unknown as Record<string, unknown>)[k] = function (this: AnalyserNode, arr: Uint8Array | Float32Array) {
			orig.call(this, arr as never);
			p.analyserCalls++;
			const mid = k === "getByteTimeDomainData" ? 128 : 0;
			for (let i = 0; i < arr.length; i++) p.analyserMax = Math.max(p.analyserMax, Math.abs(arr[i] - mid));
		};
	}
}

/** Canvas ring stats: bounding radius of non-transparent pixels, dominant color. */
const sampleCanvas = () =>
	document.querySelector("canvas")
		? (() => {
				const c = document.querySelector("canvas") as HTMLCanvasElement;
				const g = c.getContext("2d");
				if (!g) return null;
				const { width: w, height: h } = c;
				const d = g.getImageData(0, 0, w, h).data;
				let n = 0,
					rMax = 0,
					rMin = 1e9,
					R = 0,
					G = 0,
					B = 0;
				const cx = w / 2,
					cy = h / 2;
				for (let y = 0; y < h; y += 2)
					for (let x = 0; x < w; x += 2) {
						const i = (y * w + x) * 4;
						if (d[i + 3] > 20) {
							n++;
							const r = Math.hypot(x - cx, y - cy) / w;
							rMax = Math.max(rMax, r);
							rMin = Math.min(rMin, r);
							R += d[i];
							G += d[i + 1];
							B += d[i + 2];
						}
					}
				return { n, rMin: +rMin.toFixed(3), rMax: +rMax.toFixed(3), rgb: n ? [R / n, G / n, B / n].map(Math.round) : null };
			})()
		: null;

test("observe the Orb across one call", async ({ page }) => {
	const call = new CallScreen(page);
	await page.addInitScript(installProbe);
	await call.open();
	const samples: Record<string, unknown> = {};
	await call.start();
	samples.connecting = await page.evaluate(sampleCanvas);
	await expect(call.turn("Eimy")).toContainText("Hello I am Eimy", { timeout: 20_000 });
	samples.speaking = await page.evaluate(sampleCanvas);
	await page.waitForTimeout(3500);
	samples.afterReply = await page.evaluate(sampleCanvas);
	const probe = await page.evaluate(() => (window as unknown as { __probe: Probe }).__probe);
	console.log("PROBE", JSON.stringify({ probe, samples }, null, 1));
});

test("reduced motion freezes the canvas", async ({ page }) => {
	await page.emulateMedia({ reducedMotion: "reduce" });
	const call = new CallScreen(page);
	await call.open();
	await call.start();
	await page.waitForTimeout(500);
	const a = await page.evaluate(sampleCanvas);
	const dl = () => page.evaluate(() => (document.querySelector("canvas") as HTMLCanvasElement).toDataURL());
	const early = await dl();
	await page.waitForTimeout(2500);
	const lateA = await dl();
	await page.waitForTimeout(700);
	const lateB = await dl();
	console.log("SETTLED", JSON.stringify({ earlyEqLateA: early === lateA, lateAEqLateB: lateA === lateB }));
	const urlA = await page.evaluate(() => (document.querySelector("canvas") as HTMLCanvasElement).toDataURL());
	await page.waitForTimeout(700);
	const urlB = await page.evaluate(() => (document.querySelector("canvas") as HTMLCanvasElement).toDataURL());
	console.log("REDUCED", JSON.stringify({ a, identical: urlA === urlB }));
});
