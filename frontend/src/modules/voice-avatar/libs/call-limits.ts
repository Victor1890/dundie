/** The call is about to end, because we do not hear the learner. */
export function warningText(secondsLeft: number, muted = false): string {
	const s = Math.max(Math.round(secondsLeft), 0);
	const when = s >= 60 ? "in 1 minute" : s === 0 ? "now" : `in ${s} ${s === 1 ? "second" : "seconds"}`;
	return muted
		? `You are muted. The call will end ${when} unless you unmute and speak.`
		: `We cannot hear you. The call will end ${when} unless you speak.`;
}

export const ENDED_TEXT = "The call ended because we did not hear you for a while. You can start a new call.";
