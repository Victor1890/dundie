/** Microphone failures, by DOMException name. Trying again alone never fixes these. */
const MIC_ERRORS = new Map([
	[
		"NotAllowedError",
		"Dundie needs your microphone. Allow it in your browser's settings for this page, then start again.",
	],
	["NotFoundError", "We cannot find a microphone. Connect one, then start again."],
	["NotReadableError", "We cannot use your microphone. Close other apps that use it, then start again."],
]);

export function errorText(message: string, started = false): string {
	const mic = MIC_ERRORS.get(message);
	if (mic) return mic;
	if (message === "busy") return "Eimy is on another call. Try again in a moment.";
	return started ? "The call ended unexpectedly." : "The call could not start. Try again in a moment.";
}

export const OVERLOADED_TEXT = "Your connection is too slow, so some of your audio was skipped.";
