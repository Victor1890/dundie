import { describe, expect, it } from "vitest";
import { CLIPPING_MESSAGE, MicMonitor, type MicWarning, SILENT_MESSAGE } from "./mic-monitor";

const RATE = 24000;
const tone = (n: number, amp: number) => new Float32Array(n).fill(amp);

function setup() {
	const seen: MicWarning[] = [];
	const monitor = new MicMonitor((w) => seen.push(w));
	return { monitor, seen };
}

describe("MicMonitor", () => {
	it("warns when no speech is heard 20 s after session_ready", () => {
		const { monitor, seen } = setup();
		monitor.start(1000);
		monitor.push(tone(RATE, 0), 20999);
		expect(seen).toEqual([]);
		monitor.push(tone(RATE, 0), 21000);
		expect(seen.at(-1)).toBe(SILENT_MESSAGE);
	});

	it("does not warn before session_ready", () => {
		const { monitor, seen } = setup();
		monitor.push(tone(RATE, 0), 60000);
		expect(seen).toEqual([]);
	});

	it("does not warn when the learner speaks inside 20 s, and clears at first speech", () => {
		const a = setup();
		a.monitor.start(0);
		a.monitor.push(tone(RATE, 0.2), 5000);
		a.monitor.push(tone(RATE, 0), 30000);
		expect(a.seen).toEqual([]);

		const b = setup();
		b.monitor.start(0);
		b.monitor.push(tone(RATE, 0), 20000);
		expect(b.seen.at(-1)).toBe(SILENT_MESSAGE);
		b.monitor.push(tone(RATE, 0.2), 21000);
		expect(b.seen.at(-1)).toBeNull();
	});

	it("warns when 1% of samples are at full scale within 3 s, clears after 3 s clean", () => {
		const { monitor, seen } = setup();
		monitor.start(0);
		const loud = tone(1000, 0.1);
		for (let i = 0; i < 10; i++) loud[i] = 1;
		monitor.push(loud, 1000);
		expect(seen.at(-1)).toBe(CLIPPING_MESSAGE);
		monitor.push(tone(1000, 0.1), 3999);
		expect(seen.at(-1)).toBe(CLIPPING_MESSAGE);
		monitor.push(tone(1000, 0.1), 4000);
		expect(seen.at(-1)).toBeNull();
	});

	it("ignores clipping below 1%", () => {
		const { monitor, seen } = setup();
		monitor.start(0);
		const s = tone(1000, 0.1);
		for (let i = 0; i < 9; i++) s[i] = -1;
		monitor.push(s, 1000);
		expect(seen).toEqual([]);
	});

	it("reset stops warnings until the next start", () => {
		const { monitor, seen } = setup();
		monitor.start(0);
		monitor.reset();
		monitor.push(tone(RATE, 0), 30000);
		expect(seen).toEqual([]);
	});

	it("does not warn while the learner is muted, and restarts the 20 s clock on unmute", () => {
		const { monitor, seen } = setup();
		monitor.start(1000);
		monitor.setMuted(true, 2000);
		monitor.push(tone(RATE, 0), 30000);
		expect(seen).toEqual([]);
		monitor.setMuted(false, 40000);
		monitor.push(tone(RATE, 0), 59999);
		expect(seen).toEqual([]);
		monitor.push(tone(RATE, 0), 60000);
		expect(seen.at(-1)).toBe(SILENT_MESSAGE);
	});

	it("clears a silent warning when the learner mutes", () => {
		const { monitor, seen } = setup();
		monitor.start(0);
		monitor.push(tone(RATE, 0), 20000);
		expect(seen.at(-1)).toBe(SILENT_MESSAGE);
		monitor.setMuted(true, 21000);
		expect(seen.at(-1)).toBeNull();
	});

	it("keeps a mute made before session_ready", () => {
		const { monitor, seen } = setup();
		monitor.setMuted(true, 0);
		monitor.start(1000);
		monitor.push(tone(RATE, 0), 25000);
		expect(seen).toEqual([]);
	});
});
