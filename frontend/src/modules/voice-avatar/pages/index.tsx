import { useEffect, useRef } from "react";
import { CallAnnouncer } from "../components/CallAnnouncer";
import { CallEndedScreen } from "../components/CallEndedScreen";
import { CallScreen } from "../components/CallScreen";
import { StartCallScreen } from "../components/StartCallScreen";
import { call, endCall, startCall } from "../engine";
import { useCallSnapshot } from "../hooks/useCall";
import { START_FAILED } from "../libs/call-errors";
import { useCallStore } from "../store/call.store";

export function VoiceAvatarPage() {
	const { status } = useCallSnapshot();
	const ended = useCallStore((s) => s.ended);
	const endedAfter = useCallStore((s) => s.endedAfter);
	const turns = useCallStore((s) => s.turns);

	const waiting = status === "permission";
	// A call the server could not start stays on the call screen, until the learner ends it.
	const onCall = status !== "idle" || ended === START_FAILED;
	const screen = waiting ? "start" : onCall ? "call" : endedAfter === null ? "start" : "ended";

	const screenRef = useRef<HTMLDivElement>(null);
	const lastScreen = useRef(screen);

	// The button that had focus is gone. Start keyboard and screen reader users at the new screen's heading.
	useEffect(() => {
		if (lastScreen.current === screen) return;
		lastScreen.current = screen;
		screenRef.current?.querySelector("h1")?.focus({ preventScroll: true });
	}, [screen]);

	// The engine outlives React. If the page crashes, hang up instead of leaving the mic on.
	useEffect(() => () => call.stop("Page closed"), []);

	return (
		<>
			<CallAnnouncer />
			{/* A new key per screen, so each one opens scrolled to the top. */}
			<div key={screen} ref={screenRef} className="h-full overflow-x-hidden overflow-y-auto">
				{screen === "call" && <CallScreen />}
				{screen === "start" && (
					<StartCallScreen waiting={waiting} notice={ended} onStartCall={startCall} onCancel={() => endCall()} />
				)}
				{screen === "ended" && (
					<CallEndedScreen seconds={endedAfter ?? 0} turns={turns} notice={ended} onStartCall={startCall} />
				)}
			</div>
		</>
	);
}
