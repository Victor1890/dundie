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

	if (status !== "idle") return <CallScreen />;
	if (endedAfter === null) return <StartCallScreen onStartCall={startCall} notice={ended} />;
	return <CallEndedScreen seconds={endedAfter} turns={turns} notice={ended} onStartCall={startCall} />;
}
