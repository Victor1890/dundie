export function errorText(message: string): string {
	return message === "busy"
		? "Emma is on another call. Try again in a moment."
		: "The call could not start. Try again in a moment.";
}

export const OVERLOADED_TEXT = "Your connection is too slow, so some of your audio was skipped.";
