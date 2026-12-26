import { useEffect } from "react";
import { call, endCall } from "../engine";
import { useCallSnapshot } from "../hooks/useCall";
import { activityOf, callHint, SOUND_PAUSED } from "../libs/activity";
import { isSilenced } from "../libs/orb-motion";
import { useCallStore } from "../store/call.store";
import { CallLimitNotice } from "./CallLimitNotice";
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
	const { status, muted, micWarning, audioPaused } = useCallSnapshot();
	const speaking = useCallStore((s) => s.speaking);
	const startedAt = useCallStore((s) => s.startedAt);
	const warning = useCallStore((s) => s.warning);
	const overload = useCallStore((s) => s.overload);
	const started = useCallStore((s) => s.speaking || s.turns.length > 0 || s.liveText !== "");

	const activity = activityOf(status, speaking);
	const silenced = isSilenced(activity, muted);
	const live = status === "live";
	const soundPaused = live && audioPaused;
	const hint = soundPaused ? SOUND_PAUSED.hint : callHint(status, silenced, started);
	const statusText =
		status === "permission"
			? "Allow your microphone"
			: soundPaused
				? SOUND_PAUSED.status
				: silenced
					? "You are muted. Unmute to talk."
					: STATUS_TEXT[activity];

	// Leaving the page ends the call for good. Let the browser ask first.
	useEffect(() => {
		if (!live) return;
		const ask = (event: BeforeUnloadEvent) => event.preventDefault();
		window.addEventListener("beforeunload", ask);
		return () => window.removeEventListener("beforeunload", ask);
	}, [live]);

	return (
		<div className="flex min-h-full flex-col split:grid split:h-full split:grid-cols-[minmax(0,1fr)_auto] split:grid-rows-[auto_minmax(0,1fr)]">
			{/* One notice at a time, most urgent first. Stays in view when the page scrolls, unless large text makes it fill a small screen. */}
			<div className="top-0 z-2 flex flex-col items-center px-gutter not-empty:pt-[clamp(.5rem,2vh,1rem)] [@media(height>=30rem)]:sticky">
				{warning ? (
					<CallLimitNotice key={warning.endsAt} {...warning} muted={muted} />
				) : (
					(micWarning || overload) && <Notice>{micWarning ?? overload}</Notice>
				)}
			</div>

			<section
				aria-label="Call"
				className="flex shrink-0 flex-col items-center gap-[clamp(.75rem,2.4vh,1.25rem)] px-gutter pt-[clamp(.75rem,3vh,2rem)] split:col-start-1 split:row-start-2 split:overflow-y-auto"
			>
				<h1 tabIndex={-1} className="sr-only">
					Call with Eimy
				</h1>
				<CallStatusHud live={live} startedAt={startedAt} paused={muted} />

				<div className="my-auto flex flex-col items-center gap-[clamp(.5rem,2.4vh,1.5rem)]">
					<HeroWaveCanvas
						volumeRef={call.level}
						outputLevelRef={call.outputLevel}
						activity={activity}
						muted={muted}
						label={`Eimy and you, shown as two spheres. ${statusText}`}
					/>
					{/* Room for a hint, so the sphere stays put when the hint goes. */}
					<div className="text-center lg:min-h-23">
						<p className="m-0 text-xl tracking-snug lg:text-subheading lg:tracking-title">{statusText}</p>
						{hint && <p className="m-0 mt-2 max-w-85 text-ui text-muted">{hint}</p>}
					</div>
				</div>

				<CallControls isMuted={muted} onMute={call.toggleMute} onEndCall={() => endCall()} />
			</section>

			<CallSidebar />
		</div>
	);
}
