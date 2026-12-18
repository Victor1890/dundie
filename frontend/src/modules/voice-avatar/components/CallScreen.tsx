import { lazy, Suspense } from "react";
import { cn } from "@/shared/utils";
import { call, endCall } from "../engine";
import { useCallSnapshot } from "../hooks/useCall";
import { ACTIVITY_STYLE, activityOf } from "../libs/activity";
import { useCallStore } from "../store/call.store";
import { CallSidebar } from "./CallSidebar";
import { CallStatusHud } from "./CallStatusHud";
import { CallControls } from "./Controls";

const AuroraCanvas = lazy(() => import("./AuroraCanvas").then((m) => ({ default: m.AuroraCanvas })));

const NOTICE =
	"absolute inset-x-6 mx-auto max-w-md rounded-md border border-hairline bg-card px-3 py-2 text-center text-xs text-foreground";

const STATUS_TEXT = {
	connecting: "Connecting to Emma...",
	listening: "Listening intently...",
	thinking: "Thinking...",
	speaking: "Speaking gracefully...",
	ready: "",
} as const;

export function CallScreen() {
	const { status, muted, micWarning } = useCallSnapshot();
	const speaking = useCallStore((s) => s.speaking);
	const thinking = useCallStore((s) => s.thinking);
	const startedAt = useCallStore((s) => s.startedAt);
	const latency = useCallStore((s) => s.latency);
	const warning = useCallStore((s) => s.warning);
	const overload = useCallStore((s) => s.overload);

	const activity = activityOf(status, speaking, thinking);

	return (
		<div className="h-full bg-background text-foreground flex flex-col lg:flex-row w-full overflow-hidden min-h-0">
			<div className="flex-1 flex flex-col items-center justify-between p-6 md:p-8 relative border-b lg:border-b-0 lg:border-r border-hairline bg-background min-h-0">
				<CallStatusHud activity={activity} startedAt={startedAt} latency={latency} paused={muted} />

				{micWarning && (
					<p role="status" className={cn(NOTICE, "top-16")}>
						{micWarning}
					</p>
				)}
				{warning && (
					<p role="alert" className={cn(NOTICE, "top-28")}>
						{warning}
					</p>
				)}
				{overload && (
					<p role="status" className={cn(NOTICE, "top-40")}>
						{overload}
					</p>
				)}

				<div className="flex flex-col items-center justify-center my-auto gap-6">
					<div
						className={cn(
							"relative rounded-full transition-all duration-500",
							activity !== "ready" && "outline-[3px] outline-offset-2",
						)}
						style={{ outlineColor: `var(${ACTIVITY_STYLE[activity].cssVar})` }}
					>
						<Suspense>
							<AuroraCanvas
								volumeRef={call.level}
								color={ACTIVITY_STYLE[activity].cssVar}
								className="relative w-44 h-44 md:w-56 md:h-56"
								label={`Dundie avatar — ${activity}`}
							/>
						</Suspense>
					</div>
					<p className="text-center text-xs font-medium text-muted-foreground">{STATUS_TEXT[activity]}</p>
				</div>

				<div className="w-full max-w-lg">
					<CallControls isMuted={muted} onMute={call.toggleMute} onEndCall={() => endCall()} />
				</div>
			</div>

			<CallSidebar />
		</div>
	);
}
