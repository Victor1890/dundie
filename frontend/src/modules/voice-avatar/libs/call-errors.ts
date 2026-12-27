/** Microphone failures, by DOMException name or our own. Trying again alone never fixes these. */
const MIC_ERRORS = new Map([
	[
		"NotAllowedError",
		"Dundie needs your microphone. Allow it in your browser's settings for this page, then start again.",
	],
	["NotFoundError", "We cannot find a microphone. Connect one, then start again."],
	["NotReadableError", "We cannot use your microphone. Close other apps that use it, then start again."],
	["InsecurePage", "Your browser only allows the microphone on a secure page. Open Dundie at its https:// address."],
	["NoMicSupport", "This browser cannot use your microphone. Open Dundie in Chrome or Safari."],
]);

/** The server did not answer, or failed before the call was live. */
export const START_FAILED = "The call could not start. Try again in a moment.";

export function errorText(message: string, started = false): string {
	const mic = MIC_ERRORS.get(message);
	if (mic) return mic;
	if (message === "busy") return "Eimy is on another call. Try again in a moment, or try an example while you wait.";
	return started ? "The call ended unexpectedly." : START_FAILED;
}

export const OVERLOADED_TEXT = "Some of your words were missed. Please say that again.";
