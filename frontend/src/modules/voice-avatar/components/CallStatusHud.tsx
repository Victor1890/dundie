import { cn } from "@/shared/utils";
import { useSecondsSince } from "../hooks/useCall";
import { formatDuration } from "../utils/format";

interface CallStatusHudProps {
	/** The model answered and the call is running. */
	live: boolean;
	startedAt: number | null;
}

/** The call clock. It runs while muted too, like the server's call limit. */
export function CallStatusHud({ live, startedAt }: CallStatusHudProps) {
	const seconds = useSecondsSince(startedAt);

	return (
		<div className="flex w-full items-center gap-2 text-sm text-ink tabular-nums">
			<span aria-hidden="true" className={cn("size-2 rounded-full", live ? "bg-accent" : "bg-taupe")} />
			<span>{formatDuration(seconds)}</span>
		</div>
	);
}
