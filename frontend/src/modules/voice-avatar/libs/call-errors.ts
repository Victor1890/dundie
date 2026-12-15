export function errorText(message: string, started = false): string {
	if (message === "busy") return "Emma is on another call. Try again in a moment.";
	return started
		? "The call ended unexpectedly."
		: "The call could not start. Try again in a moment.";
}

export const OVERLOADED_TEXT = "Your connection is too slow, so some of your audio was skipped.";
