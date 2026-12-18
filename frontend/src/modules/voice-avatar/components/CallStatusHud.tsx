import { cn } from "@/shared/utils";
import { useActiveSeconds } from "../hooks/useCall";
import { ACTIVITY_STYLE, type Activity } from "../libs/activity";
import { formatDuration, formatLatency } from "../utils/format";
import { ConversationActivity } from "./ConversationActivity";

interface CallStatusHudProps {
	activity: Activity;
	startedAt: number | null;
	latency: number;
	/** The call clock stops while the user is muted. */
	paused: boolean;
}

export function CallStatusHud({ activity, startedAt, latency, paused }: CallStatusHudProps) {
	const { label, cssVar, bgColor } = ACTIVITY_STYLE[activity];
	const seconds = useActiveSeconds(startedAt, paused);

	return (
		<div className="w-full flex items-center justify-between">
			<ConversationActivity label={label} color={`var(${cssVar})`} bgColor={bgColor} />

			<div className="flex items-center gap-4 text-xs font-mono text-muted-foreground">
				<span
					className={cn(paused ? "text-muted-foreground" : "text-foreground")}
					title={paused ? "Paused while muted" : undefined}
				>
					{formatDuration(seconds)}
				</span>
				<span>Latency: {formatLatency(latency)}ms</span>
			</div>
		</div>
	);
}
