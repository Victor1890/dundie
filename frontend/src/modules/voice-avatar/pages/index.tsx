import { CallScreen } from "../components/CallScreen";
import { StartCallScreen } from "../components/StartCallScreen";
import { startCall } from "../engine";
import { useCallSnapshot } from "../hooks/useCall";
import { useCallStore } from "../store/call.store";

export function VoiceAvatarPage() {
	const { status } = useCallSnapshot();
	const ended = useCallStore((s) => s.ended);

	return status === "idle" ? <StartCallScreen onStartCall={startCall} notice={ended} /> : <CallScreen />;
}
