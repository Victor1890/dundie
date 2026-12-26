export type CallLimitReason = "time_limit" | "silence";

const WHY: Record<CallLimitReason, string> = {
	time_limit: "the call reached its time limit",
	silence: "we did not hear you for a while",
};

export function warningText(reason: CallLimitReason, secondsLeft: number, muted = false): string {
	const s = Math.max(Math.round(secondsLeft), 0);
	const when = s >= 60 ? "in 1 minute" : s === 0 ? "now" : `in ${s} ${s === 1 ? "second" : "seconds"}`;
	if (reason === "silence" && muted) return `You are muted. The call will end ${when} unless you unmute and speak.`;
	return reason === "silence"
		? `We cannot hear you. The call will end ${when} unless you speak.`
		: `The call will end ${when} because it reached its time limit.`;
}

export function endedText(reason: CallLimitReason): string {
	return `The call ended because ${WHY[reason]}. You can start a new call.`;
}
