import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { keepAwake } from "./keep-awake";

const release = vi.fn(async () => {});
const request = vi.fn(async () => ({ release }));
const flush = () => new Promise((r) => setTimeout(r, 0));

beforeEach(() => {
	vi.clearAllMocks();
	vi.stubGlobal("document", Object.assign(new EventTarget(), { visibilityState: "visible" }));
	vi.stubGlobal("navigator", { wakeLock: { request } });
});
afterEach(() => vi.unstubAllGlobals());

it("asks again when the page comes back, and releases at the end", async () => {
	const allowSleep = keepAwake();
	await flush();
	document.dispatchEvent(new Event("visibilitychange"));
	await flush();
	expect(request).toHaveBeenCalledTimes(2);
	allowSleep();
	expect(release).toHaveBeenCalledTimes(1);
	document.dispatchEvent(new Event("visibilitychange"));
	expect(request).toHaveBeenCalledTimes(2);
});

it("releases a lock that arrives after the call ended", async () => {
	keepAwake()();
	await flush();
	expect(release).toHaveBeenCalledTimes(1);
});

it("does not throw in a browser without wake lock", async () => {
	vi.stubGlobal("navigator", {});
	keepAwake()();
	await flush();
});
