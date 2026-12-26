import { cn } from "@/shared/utils";
import { useActiveSeconds } from "../hooks/useCall";
import { formatDuration } from "../utils/format";

interface CallStatusHudProps {
	/** The model answered and the call is running. */
	live: boolean;
	startedAt: number | null;
	/** The call clock stops while the user is muted. */
	paused: boolean;
}

export function CallStatusHud({ live, startedAt, paused }: CallStatusHudProps) {
	const seconds = useActiveSeconds(startedAt, paused);

	return (
		<div className="flex w-full items-center gap-2 text-sm text-muted tabular-nums">
			<span aria-hidden="true" className={cn("size-2 rounded-full", live && !paused ? "bg-accent" : "bg-taupe")} />
			<span className={cn(!paused && "text-ink")} title={paused ? "Paused while muted" : undefined}>
				{formatDuration(seconds)}
			</span>
			{paused && <span>Paused while muted</span>}
		</div>
	);
}
