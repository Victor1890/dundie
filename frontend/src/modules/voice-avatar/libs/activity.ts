import type { CallStatus } from "../engine";

export type Activity = "connecting" | "listening" | "speaking" | "ready";

/** What Eimy is doing, from the call status and the server's `speaking` flag. */
export function activityOf(status: CallStatus, speaking: boolean): Activity {
	if (status === "idle" || status === "permission") return "ready";
	if (status === "connecting") return "connecting";
	return speaking ? "speaking" : "listening";
}

/** The system paused the call's sound, and the browser needs a tap to start it again. */
export const SOUND_PAUSED = { status: "The sound is paused", hint: "Tap anywhere or press a key to continue." };

/** What a screen reader says when the call changes. Not who is speaking: the learner hears that. */
export function statusAnnouncement(status: CallStatus, muted: boolean): string {
	switch (status) {
		case "idle":
			return "";
		case "permission":
			return "Allow your microphone. The call starts when you allow it.";
		case "connecting":
			return "Connecting to Eimy...";
		case "live":
			return muted ? "You are muted. Unmute to talk." : "Connected. You can talk to Eimy now.";
	}
}

/** What to do next, under the status. Gone once anyone has spoken: nothing decides who goes first, so we ask the learner to. */
export function callHint(status: CallStatus, silenced: boolean, started: boolean): string | null {
	switch (status) {
		case "permission":
			return "Your browser is asking to use it. The call starts when you allow it.";
		case "connecting":
			return "This takes a few seconds. Then say hello.";
		case "live":
			return silenced || started ? null : "Say hello to start.";
		default:
			return null;
	}
}
