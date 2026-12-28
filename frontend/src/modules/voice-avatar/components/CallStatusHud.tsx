import { useSecondsSince } from "../hooks/useCall";
import { formatDuration } from "../utils/format";

interface CallStatusHudProps {
	startedAt: number | null;
}

/** The call clock. It runs while muted too, like the server's call limit. */
export function CallStatusHud({ startedAt }: CallStatusHudProps) {
	const seconds = useSecondsSince(startedAt);

	return (
		<div className="flex w-full items-center gap-2 text-sm text-ink tabular-nums">
			<span aria-hidden="true" className="size-2 rounded-full bg-accent" />
			<span>{formatDuration(seconds)}</span>
		</div>
	);
}
