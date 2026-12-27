import { useState } from "react";
import { cn } from "@/shared/utils";
import { useCallSnapshot } from "../hooks/useCall";
import { useCallStore } from "../store/call.store";
import { CallLimitNotice } from "./CallLimitNotice";
import { Notice } from "./Notice";

/**
 * One notice at a time, most urgent first. It floats over the call, so nothing moves when it comes and goes.
 * Only when large text would make it cover a small screen does it take its own space.
 */
export function CallNotice() {
	const { muted, micWarning } = useCallSnapshot();
	const warning = useCallStore((s) => s.warning);
	const overload = useCallStore((s) => s.overload);
	const current = warning ?? micWarning ?? overload;

	// Keep the last notice on the page while it fades out.
	const [last, setLast] = useState(current);
	if (current && current !== last) setLast(current);

	return (
		<div className="top-0 z-2 [@media(height>=30rem)]:sticky [@media(width>=18rem)_and_(height>=20rem)]:h-0">
			<div
				className={cn(
					// Small: over the call clock, a little wider so its dot stays hidden. Wide: under the clock, above the sphere.
					"flex flex-col items-center px-[calc(var(--spacing-gutter)-.5rem)] pt-[clamp(.5rem,2vh,1rem)] transition-[opacity,translate,visibility] duration-300 ease-out motion-reduce:transition-none max-lg:*:max-w-none lg:px-gutter lg:pt-[calc(clamp(.75rem,3vh,2rem)+1.75rem)]",
					!current && "invisible -translate-y-2 opacity-0 [@media(width<18rem)_or_(height<20rem)]:hidden",
				)}
			>
				{typeof last === "string" ? (
					<Notice className="shadow-card">{last}</Notice>
				) : (
					last && <CallLimitNotice key={last.endsAt} {...last} muted={muted} />
				)}
			</div>
		</div>
	);
}
