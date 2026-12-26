import type { CallStatus } from "../engine";

export type Activity = "connecting" | "listening" | "speaking" | "ready";

/** What Eimy is doing, from the call status and the server's `speaking` flag. */
export function activityOf(status: CallStatus, speaking: boolean): Activity {
	if (status === "idle" || status === "permission") return "ready";
	if (status === "connecting") return "connecting";
	return speaking ? "speaking" : "listening";
}
