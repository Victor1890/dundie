import { useEffect } from "react";
import { call, endCall } from "../engine";
import { useCallSnapshot } from "../hooks/useCall";
import { callHint, RECONNECTING, SOUND_PAUSED } from "../libs/activity";
import { isSilenced } from "../libs/orb-motion";
import { useCallStore } from "../store/call.store";
import { CallNotice } from "./CallNotice";
import { CallSidebar } from "./CallSidebar";
import { CallControls } from "./Controls";
import { HeroWaveCanvas } from "./HeroWaveCanvas";

const STATUS_TEXT = {
	listening: "Eimy is listening",
	speaking: "Eimy is speaking",
} as const;

/** A live call. Until the model answers, the learner is on the start screen. */
export function CallScreen() {
	const { status, muted, audioPaused } = useCallSnapshot();
	const speaking = useCallStore((s) => s.speaking);
	const started = useCallStore((s) => s.speaking || s.turns.length > 0 || s.liveText !== "");

	const activity = speaking ? "speaking" : "listening";
	const silenced = isSilenced(activity, muted);
	const interruption = status === "reconnecting" ? RECONNECTING : audioPaused ? SOUND_PAUSED : null;
	const hint = interruption ? interruption.hint : callHint(silenced, started);
	const statusText = interruption?.status ?? (silenced ? "You are muted. Unmute to talk." : STATUS_TEXT[activity]);

	// Leaving the page ends the call for good. Let the browser ask first.
	useEffect(() => {
		const ask = (event: BeforeUnloadEvent) => event.preventDefault();
		window.addEventListener("beforeunload", ask);
		return () => window.removeEventListener("beforeunload", ask);
	}, []);

	return (
		<div className="flex min-h-full flex-col split:grid split:h-full split:grid-cols-[minmax(0,1fr)_auto] split:grid-rows-[auto_minmax(0,1fr)]">
			<CallNotice />

			{/* Small: extra room on top, so a notice does not cover the sphere. */}
			<section
				aria-label="Call"
				className="flex shrink-0 flex-col items-center gap-[clamp(.75rem,2.4vh,1.25rem)] px-gutter pt-[calc(clamp(.75rem,3vh,2rem)+2.5rem)] lg:pt-[clamp(.75rem,3vh,2rem)] split:col-start-1 split:row-start-2 split:overflow-y-auto"
			>
				<h1 tabIndex={-1} className="sr-only">
					Call with Eimy
				</h1>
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
