import { beforeEach, describe, expect, it, vi } from "vitest";
import { useCallStore } from "../store/call.store";
import { applyMessage } from "./messages";
import type { TextMessage } from "./types";

const endCall = vi.fn();
let wasLive = true;
const send = (m: TextMessage) => applyMessage(m, { endCall, wasLive: () => wasLive });
const state = () => useCallStore.getState();

beforeEach(() => {
	useCallStore.getState().reset();
	endCall.mockClear();
	wasLive = true;
});

describe("applyMessage", () => {
	it("a user sentence adds a turn, records latency and starts thinking", () => {
		state().setSpeaking(true);
		send({ type: "full_transcription", text: "I goed home", confidence: 1, latency_ms: 120 });
		expect(state().turns).toMatchObject([{ speaker: "you", text: "I goed home" }]);
		expect(state()).toMatchObject({ latency: 120, thinking: true, speaking: false });
	});

	it("streams Eimy's words as live text, then replaces them with one turn", () => {
    for (const text of [" N", "ice", " try", "!"]) {
      send({ type: "assistant_text", text });
    }

		expect(state().liveText).toBe("Nice try!");
		send({ type: "full_response", text: "Nice try!", done: true, latency_ms: 90 });
		expect(state().liveText).toBe("");
		expect(state().turns).toMatchObject([{ speaker: "eimy", text: "Nice try!" }]);
		expect(state().latency).toBe(90);
	});

	it("speaking ends the thinking phase", () => {
		send({ type: "full_transcription", text: "hi", confidence: 1, latency_ms: 1 });
		send({ type: "speaking", speaking: true });
		expect(state()).toMatchObject({ speaking: true, thinking: false });
	});

	it("stores grammar insights", () => {
		send({ type: "grammar_insight", original: "a", corrected: "b", suggestions: [], latency_ms: 1 });
		expect(state().insights).toMatchObject([{ original: "a", corrected: "b" }]);
	});

	it("sets and clears the limit warning", () => {
		send({ type: "call_warning", reason: "silence", seconds_left: 30 });
		expect(state().warning).toContain("30 seconds");
		send({ type: "call_warning_cleared" });
		expect(state().warning).toBeNull();
	});

	it("hangs up with a reason on call_ended", () => {
		send({ type: "call_ended", reason: "time_limit" });
		expect(endCall).toHaveBeenCalledWith(expect.stringContaining("time limit"));
	});

	it("explains an error differently before and after the call went live", () => {
		wasLive = false;
		send({ type: "error", code: "x", message: "boom", retryable: false });
		wasLive = true;
		send({ type: "error", code: "x", message: "boom", retryable: false });
		expect(endCall.mock.calls[0][0]).toContain("could not start");
		expect(endCall.mock.calls[1][0]).toContain("ended unexpectedly");
	});

	it("shows the overload notice for a few seconds", () => {
		vi.useFakeTimers();
		send({ type: "overloaded", latency_ms: 5 });
		expect(state().overload).not.toBeNull();
		vi.advanceTimersByTime(4000);
		expect(state().overload).toBeNull();
		vi.useRealTimers();
	});
});

describe("call store", () => {
	it("begin clears the previous call, end keeps only the reason", () => {
		state().addTurn("you", "old");
		state().end("bye");
		expect(state()).toMatchObject({ turns: [], ended: "bye", startedAt: null });
		state().begin(1000);
		expect(state()).toMatchObject({ ended: null, startedAt: 1000 });
	});
});
