import { beforeEach, describe, expect, it, vi } from "vitest";
import { useCallStore } from "../store/call.store";
import { applyMessage } from "./messages";
import type { TextMessage } from "./types";

const endCall = vi.fn();
let wasLive = true;
const send = (m: TextMessage) => applyMessage(m, { endCall, wasLive: () => wasLive });
const state = () => useCallStore.getState();

beforeEach(() => {
	useCallStore.getState().begin();
	endCall.mockClear();
	wasLive = true;
});

describe("applyMessage", () => {
	it("a late learner transcript adds a turn and leaves Eimy speaking", () => {
		state().setSpeaking(true);
		send({ type: "full_transcription", text: "I goed home", confidence: 1, latency_ms: 120 });
		expect(state().turns).toMatchObject([{ speaker: "you", text: "I goed home" }]);
		expect(state().speaking).toBe(true);
	});

	it("streams Eimy's words as live text, then replaces them with one turn", () => {
		for (const text of [" N", "ice", " try", "!"]) {
			send({ type: "assistant_text", text });
		}

		expect(state().liveText).toBe("Nice try!");
		send({ type: "full_response", text: "Nice try!", done: true, latency_ms: 90 });
		expect(state().liveText).toBe("");
		expect(state().turns).toMatchObject([{ speaker: "eimy", text: "Nice try!" }]);
	});

	it("a dropped connection keeps the words so far as a turn, and the call length", () => {
		state().goLive(1000);
		send({ type: "assistant_text", text: " Tell me" });
		send({ type: "speaking", speaking: true });
		send({ type: "call_warning", seconds_left: 30 });
		state().interrupt();
		expect(state().turns).toMatchObject([{ speaker: "eimy", text: "Tell me" }]);
		expect(state()).toMatchObject({ liveText: "", speaking: false, warning: null });
		state().goLive(9000);
		expect(state().startedAt).toBe(1000);
	});

	it("counts the call length from when the model is ready, not at the click", () => {
		state().begin();
		expect(state().startedAt).toBeNull();
		send({ type: "session_ready", session_id: "s", latency_ms: 1 });
		expect(state().startedAt).not.toBeNull();
	});

	it("stores grammar insights", () => {
		send({ type: "grammar_insight", original: "a", corrected: "b", suggestions: [], latency_ms: 1 });
		expect(state().insights).toMatchObject([{ original: "a", corrected: "b" }]);
	});

	it("sets and clears the silence warning", () => {
		const before = Date.now();
		send({ type: "call_warning", seconds_left: 30 });
		expect(state().warning?.endsAt).toBeGreaterThanOrEqual(before + 30_000);
		send({ type: "call_warning_cleared" });
		expect(state().warning).toBeNull();
	});

	it("hangs up and says why on call_ended", () => {
		send({ type: "call_ended" });
		expect(endCall).toHaveBeenCalledWith(expect.stringContaining("did not hear you"));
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
	it("end keeps the transcript, the reply in progress and the call length; begin clears them", () => {
		state().goLive(1000);
		state().addTurn("you", "hello");
		state().appendLive(" Hi there");
		state().end("bye", 66_500);
		expect(state()).toMatchObject({
			turns: [
				{ speaker: "you", text: "hello" },
				{ speaker: "eimy", text: "Hi there" },
			],
			liveText: "",
			ended: "bye",
			endedAfter: 65,
			startedAt: null,
		});
		state().begin();
		expect(state()).toMatchObject({ turns: [], ended: null, endedAfter: null });
	});

	it("a call that never went live has no length", () => {
		state().begin();
		state().end("failed", 5000);
		expect(state()).toMatchObject({ ended: "failed", endedAfter: null });
	});
});
