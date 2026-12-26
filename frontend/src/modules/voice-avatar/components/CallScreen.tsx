import { call, endCall } from "../engine";
import { useCallSnapshot } from "../hooks/useCall";
import { activityOf } from "../libs/activity";
import { warningText } from "../libs/call-limits";
import { isSilenced } from "../libs/orb-motion";
import { useCallStore } from "../store/call.store";
import { CallSidebar } from "./CallSidebar";
import { CallStatusHud } from "./CallStatusHud";
import { CallControls } from "./Controls";
import { HeroWaveCanvas } from "./HeroWaveCanvas";
import { Notice } from "./Notice";

const STATUS_TEXT = {
	connecting: "Connecting to Eimy...",
	listening: "Eimy is listening",
	speaking: "Eimy is speaking",
	ready: "",
} as const;

export function CallScreen() {
	const { status, muted, micWarning } = useCallSnapshot();
	const speaking = useCallStore((s) => s.speaking);
	const startedAt = useCallStore((s) => s.startedAt);
	const warning = useCallStore((s) => s.warning);
	const overload = useCallStore((s) => s.overload);

	const activity = activityOf(status, speaking);
	const statusText = isSilenced(activity, muted) ? "You are muted. Unmute to talk." : STATUS_TEXT[activity];

	return (
		<div className="flex min-h-full flex-col lg:grid lg:h-full lg:grid-cols-[minmax(0,1fr)_auto] lg:grid-rows-[auto_minmax(0,1fr)]">
			{/* Sticky, so a warning stays in view when a small screen scrolls. */}
			<div className="sticky top-0 z-1 flex flex-col items-center gap-2 px-gutter not-empty:pt-4 lg:static">
				{micWarning && <Notice>{micWarning}</Notice>}
				{warning && <Notice role="alert">{warningText(warning.reason, warning.secondsLeft, muted)}</Notice>}
				{overload && <Notice>{overload}</Notice>}
			</div>

			<section
				aria-label="Call"
				className="flex shrink-0 flex-col items-center gap-5 px-gutter py-5 lg:col-start-1 lg:row-start-2 lg:overflow-y-auto lg:py-8"
			>
				<CallStatusHud live={status === "live"} startedAt={startedAt} paused={muted} />

				<div className="my-auto flex flex-col items-center gap-4 lg:gap-6">
					<HeroWaveCanvas
						volumeRef={call.level}
						outputLevelRef={call.outputLevel}
						activity={activity}
						muted={muted}
						label={`Eimy and you, shown as two spheres. ${statusText}`}
					/>
					<p className="m-0 text-center text-xl tracking-snug lg:text-subheading lg:tracking-title">{statusText}</p>
				</div>

				<CallControls isMuted={muted} onMute={call.toggleMute} onEndCall={() => endCall()} />
			</section>

			<CallSidebar />
		</div>
	);
}
