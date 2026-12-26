import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { keepRunning } from "./keep-running";

class FakeContext extends EventTarget {
	state = "running";
	resume = vi.fn(async () => {});
	become(state: string) {
		this.state = state;
		this.dispatchEvent(new Event("statechange"));
	}
}

let context: FakeContext;
let onPaused: ReturnType<typeof vi.fn<(paused: boolean) => void>>;
const watch = () => keepRunning(context as unknown as AudioContext, onPaused);

beforeEach(() => {
	vi.useFakeTimers();
	vi.stubGlobal("document", new EventTarget());
	context = new FakeContext();
	onPaused = vi.fn();
});
afterEach(() => {
	vi.useRealTimers();
	vi.unstubAllGlobals();
});

it("resumes at once and says nothing about a short stop", () => {
	watch();
	context.become("interrupted");
	expect(context.resume).toHaveBeenCalledTimes(1);
	context.become("running");
	vi.advanceTimersByTime(5000);
	expect(onPaused).not.toHaveBeenCalled();
});

it("reports a longer stop, tries again on a tap, and reports the recovery", () => {
	watch();
	context.become("suspended");
	vi.advanceTimersByTime(500);
	expect(onPaused).toHaveBeenLastCalledWith(true);
	document.dispatchEvent(new Event("pointerup"));
	expect(context.resume).toHaveBeenCalledTimes(2);
	context.become("running");
	expect(onPaused).toHaveBeenLastCalledWith(false);
});

it("reports a context that never started", () => {
	context.state = "suspended";
	watch();
	vi.advanceTimersByTime(500);
	expect(onPaused).toHaveBeenCalledWith(true);
});

it("does nothing after it is stopped", () => {
	const stop = watch();
	context.become("suspended");
	stop();
	vi.advanceTimersByTime(500);
	document.dispatchEvent(new Event("pointerup"));
	expect(onPaused).not.toHaveBeenCalled();
	expect(context.resume).toHaveBeenCalledTimes(1);
});
