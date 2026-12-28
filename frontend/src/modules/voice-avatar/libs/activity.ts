import type { CallStatus } from "../engine";

/** What Eimy is doing in a live call. */
export type Activity = "listening" | "speaking";

/** The system paused the call's sound, and the browser needs a tap to start it again. */
export const SOUND_PAUSED = { status: "The sound is paused", hint: "Tap anywhere or press a key to continue." };

/** The connection dropped. The next one is a new conversation, so say that Eimy forgets this one. */
export const RECONNECTING = { status: "Reconnecting to Eimy…", hint: "You will start a new conversation." };

/** What a screen reader says when the call changes. Not who is speaking: the learner hears that. */
export function statusAnnouncement(status: CallStatus, muted: boolean): string {
	switch (status) {
		case "idle":
		case "permission": // The start screen says this itself.
			return "";
		case "connecting":
			return "Connecting to Eimy...";
		case "reconnecting":
			return `${RECONNECTING.status} ${RECONNECTING.hint}`;
		case "live":
			return muted ? "You are muted. Unmute to talk." : "Connected. You can talk to Eimy now.";
	}
}

/** What to do next, under the status. Gone once anyone has spoken: nothing decides who goes first, so we ask the learner to. */
export function callHint(silenced: boolean, started: boolean): string | null {
	return silenced || started ? null : "Say hello to start.";
}
