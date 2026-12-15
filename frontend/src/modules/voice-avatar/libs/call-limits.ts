export type CallLimitReason = "time_limit" | "silence";

const WHY: Record<CallLimitReason, string> = {
	time_limit: "the call reached its time limit",
	silence: "we did not hear you for a while",
};

export function warningText(reason: CallLimitReason, secondsLeft: number): string {
	const s = Math.max(Math.round(secondsLeft), 0);
	const when = s >= 60 ? "in 1 minute" : `in ${s} seconds`;
	return reason === "silence"
		? `We cannot hear you. The call will end ${when} unless you speak.`
		: `The call will end ${when} because it reached its time limit.`;
}

export function endedText(reason: CallLimitReason): string {
	return `The call ended because ${WHY[reason]}. You can start a new call.`;
}
