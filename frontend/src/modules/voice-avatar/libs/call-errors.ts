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

export function errorText(message: string, started = false): string {
	const mic = MIC_ERRORS.get(message);
	if (mic) return mic;
	if (message === "busy") return "Eimy is on another call. Try again in a moment.";
	// Not live yet: the server did not answer, or failed first.
	return started ? "The call ended unexpectedly." : "The call could not start. Try again in a moment.";
}

export const OVERLOADED_TEXT = "Some of your words were missed. Please say that again.";
