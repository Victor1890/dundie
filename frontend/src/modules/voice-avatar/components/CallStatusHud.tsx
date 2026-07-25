import { formatDuration } from "../utils/format";
import { ConversationActivity } from "./ConversationActivity";

interface CallStatusHudProps {
	callDuration: number;
	label: string;
	color: string;
	bgColor: string;
}

export function CallStatusHud({ callDuration, label, color, bgColor }: CallStatusHudProps) {
	return (
		<div className="w-full flex items-center justify-between">
			<ConversationActivity label={label} color={color} bgColor={bgColor} />

			<div className="flex items-center gap-4 text-xs font-mono text-muted-foreground">
				<span className="text-foreground">{formatDuration(callDuration)}</span>
				{/* TODO: replace with real latency measurement */}
				<span>Latency: 42ms</span>
			</div>
		</div>
	);
}
