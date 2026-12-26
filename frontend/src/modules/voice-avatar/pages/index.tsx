import { CallEndedScreen } from "../components/CallEndedScreen";
import { CallScreen } from "../components/CallScreen";
import { StartCallScreen } from "../components/StartCallScreen";
import { startCall } from "../engine";
import { useCallSnapshot } from "../hooks/useCall";
import { useCallStore } from "../store/call.store";

export function VoiceAvatarPage() {
	const { status } = useCallSnapshot();
	const ended = useCallStore((s) => s.ended);
	const endedAfter = useCallStore((s) => s.endedAfter);
	const turns = useCallStore((s) => s.turns);

	const screen = status !== "idle" ? "call" : endedAfter === null ? "start" : "ended";

	return (
		// A new key per screen, so each one opens scrolled to the top.
		<div key={screen} className="h-full overflow-x-hidden overflow-y-auto">
			{screen === "call" && <CallScreen />}
			{screen === "start" && <StartCallScreen onStartCall={startCall} notice={ended} />}
			{screen === "ended" && (
				<CallEndedScreen seconds={endedAfter ?? 0} turns={turns} notice={ended} onStartCall={startCall} />
			)}
		</div>
	);
}
