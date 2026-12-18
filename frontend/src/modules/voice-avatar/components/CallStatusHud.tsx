import { useElapsedSeconds } from "../hooks/useCall";
import { ACTIVITY_STYLE, type Activity } from "../libs/activity";
import { formatDuration, formatLatency } from "../utils/format";
import { ConversationActivity } from "./ConversationActivity";

interface CallStatusHudProps {
	activity: Activity;
	startedAt: number | null;
	latency: number;
}

export function CallStatusHud({ activity, startedAt, latency }: CallStatusHudProps) {
	const { label, cssVar, bgColor } = ACTIVITY_STYLE[activity];
	const seconds = useElapsedSeconds(startedAt);

	return (
		<div className="w-full flex items-center justify-between">
			<ConversationActivity label={label} color={`var(${cssVar})`} bgColor={bgColor} />

			<div className="flex items-center gap-4 text-xs font-mono text-muted-foreground">
				<span className="text-foreground">{formatDuration(seconds)}</span>
				<span>Latency: {formatLatency(latency)}ms</span>
			</div>
		</div>
	);
}
