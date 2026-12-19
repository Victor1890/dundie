import type { CallStatus } from "../engine";

export type Activity = "connecting" | "listening" | "thinking" | "speaking" | "ready";

interface ActivityStyle {
	label: string;
	/** CSS variable that colors the status pill and the orb. */
	cssVar: string;
	bgColor: string;
}

export const ACTIVITY_STYLE: Record<Activity, ActivityStyle> = {
	connecting: { label: "Connecting", cssVar: "--avatar-accent", bgColor: "var(--surface-strong)" },
	listening: { label: "Listening", cssVar: "--primary", bgColor: "var(--primary-glow)" },
	thinking: {
		label: "Thinking",
		cssVar: "--timeline-thinking",
		bgColor: "color-mix(in srgb, var(--timeline-thinking) 15%, transparent)",
	},
	speaking: {
		label: "Speaking",
		cssVar: "--timeline-grep",
		bgColor: "color-mix(in srgb, var(--timeline-grep) 15%, transparent)",
	},
	ready: { label: "Ready", cssVar: "--avatar-accent", bgColor: "var(--surface-strong)" },
};

/** What Emma is doing, from the call status and the two server flags. */
export function activityOf(status: CallStatus, speaking: boolean, thinking: boolean): Activity {
	if (status === "idle") return "ready";
	if (status === "connecting") return "connecting";
	if (speaking) return "speaking";
	if (thinking) return "thinking";
	return "listening";
}
