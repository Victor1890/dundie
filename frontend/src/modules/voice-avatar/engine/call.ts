import { errorText } from "../libs/call-errors";
import { useCallStore } from "../store/call.store";
import { applyMessage } from "./messages";
import { browserPorts } from "./runtime";
import { createCallSession } from "./session";

/** The one call of this tab. */
export const call = createCallSession(browserPorts, {
	// Not on the click: until the mic is open, the learner can still go back to the last call.
	onConnect: () => useCallStore.getState().begin(),
	onMessage: (message) =>
		applyMessage(message, {
			wasLive: () => call.getSnapshot().status === "live",
			endCall: (notice) => endCall(notice),
		}),
	onError: (message) => {
		console.error("[call]", message);
		endCall(errorText(message, call.getSnapshot().status === "live"));
	},
});

export function startCall() {
	call.start();
}

/** Hang up. Pass a `notice` to explain why on the next screen. */
export function endCall(notice: string | null = null) {
	call.stop();
	useCallStore.getState().end(notice, Date.now());
}
