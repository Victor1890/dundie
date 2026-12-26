import { Mic, MicOff, PhoneOff } from "lucide-react";
import { Button } from "@/shared/components/button";

interface CallControlsProps {
	isMuted: boolean;
	onMute: () => void;
	onEndCall: () => void;
}

export function CallControls({ isMuted, onMute, onEndCall }: CallControlsProps) {
	const MicIcon = isMuted ? MicOff : Mic;

	return (
		<div className="flex items-center justify-center gap-3">
			<Button onClick={onMute} aria-pressed={isMuted} variant={isMuted ? "dark" : "light"} className="min-w-33">
				<MicIcon className="size-4.5" />
				{isMuted ? "Unmute" : "Mute"}
			</Button>
			<Button onClick={onEndCall} variant="light" className="min-w-33">
				<PhoneOff className="size-4.5" />
				End call
			</Button>
		</div>
	);
}
